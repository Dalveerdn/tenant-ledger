import re
from io import StringIO
from datetime import datetime, timezone
import pandas as pd
import requests

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, HttpUrl
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.auth import get_current_user, get_db
from src.models.user import User
from src.models.client import Client
from sqlalchemy.dialects.postgresql import insert

from uuid import UUID
from src.models.ingestion_batch import (
    IngestionBatch,
    IngestionSource,
    IngestionStatus,
)

from datetime import datetime
from src.models.transaction import (
    Transaction,
    TransactionType,
    TransactionStatus,
    TransactionSource,
)

from src.models.audit_log import (
    AuditLog,
    AuditAction,
    AuditEntityType,
)

router = APIRouter(
    prefix="/api/ingestion",
    tags=["Transaction Ingestion"],
)

from sqlalchemy import select, func

@router.get("/transactions/count")
def get_transaction_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    firm_id = current_user.firm_id

    total_records = db.scalar(
        select(func.count())
        .select_from(Transaction)
        .where(Transaction.firm_id == firm_id)
    )

    print(f"Total transactions for firm {firm_id}: {total_records}")

    return {
        "firm_id": str(firm_id),
        "total_transactions": total_records,
    }

REQUIRED_COLUMNS = {
    "external_reference",
    "client_id",
    "transaction_type",
    "amount",
    "currency",
    "transaction_date",
}

ALLOWED_TYPES = {
    "deposit",
    "withdrawal",
    "fee",
    "transfer",
}

ALLOWED_CURRENCIES = {
    "USD",
    "CAD",
    "INR",
}

class SheetIngestionRequest(BaseModel):
    sheet_url: HttpUrl


def fetch_spreadsheet(sheet_url: str) -> pd.DataFrame:

    match = re.search(
        r"docs\.google\.com/spreadsheets/d/([a-zA-Z0-9_-]+)",
        sheet_url,
    )

    if not match:
        raise HTTPException(
            status_code=400,
            detail="Invalid Google Sheets URL.",
        )

    sheet_id = match.group(1)

    csv_url = (
        f"https://docs.google.com/spreadsheets/d/"
        f"{sheet_id}/export?format=csv"
    )

    try:
        response = requests.get(csv_url, timeout=15)
        response.raise_for_status()

        df = pd.read_csv(StringIO(response.text))

    except requests.RequestException:
        raise HTTPException(
            status_code=400,
            detail="Unable to fetch public spreadsheet.",
        )

    except pd.errors.ParserError:
        raise HTTPException(
            status_code=400,
            detail="Invalid spreadsheet format.",
        )

    if df.empty:
        raise HTTPException(
            status_code=400,
            detail="Spreadsheet contains no records.",
        )

    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )

    return df



def validate_spreadsheet(df: pd.DataFrame, firm_id):

    missing_columns = REQUIRED_COLUMNS - set(df.columns)

    if missing_columns:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Required columns are missing.",
                "missing_columns": sorted(missing_columns),
            },
        )

    df = df.copy()

    df["client_id"] = df["client_id"].astype("string").str.strip()
    df["transaction_type"] = df["transaction_type"].astype("string").str.strip().str.lower()
    df["currency"] = df["currency"].astype("string").str.strip().str.upper()
    df["external_reference"] = df["external_reference"].astype("string").str.strip()

    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")

    parsed_dates = pd.to_datetime(
        df["transaction_date"],
        errors="coerce",
        utc=True,
    )

    invalid_client_id = (
        df["client_id"].isna()
        | ~df["client_id"].str.fullmatch(
            r"[0-9a-fA-F-]{36}", na=False
        )
    )

    invalid_type = ~df["transaction_type"].isin(ALLOWED_TYPES)

    invalid_amount = (
        df["amount"].isna()
        | (df["amount"] <= 0)
        | (df["amount"] % 1 != 0)
    )

    invalid_currency = ~df["currency"].isin(ALLOWED_CURRENCIES)

    invalid_reference = (
        df["external_reference"].isna()
        | df["external_reference"].eq("")
    )

    invalid_date = (
        parsed_dates.isna()
        | (parsed_dates > pd.Timestamp.now(tz="UTC"))
    )

    invalid_mask = (
        invalid_client_id
        | invalid_type
        | invalid_amount
        | invalid_currency
        | invalid_reference
        | invalid_date
    )

    invalid_df = df[invalid_mask].copy()
    valid_df = df[~invalid_mask].copy()

    valid_df["firm_id"] = firm_id
    invalid_df["firm_id"] = str(firm_id)

    valid_df["amount"] = valid_df["amount"].astype(int)

    invalid_records = []

    for index, row in invalid_df.iterrows():

        errors = []

        if invalid_client_id.loc[index]:
            errors.append("Invalid or missing client ID.")

        if invalid_type.loc[index]:
            errors.append("Invalid transaction type.")

        if invalid_amount.loc[index]:
            errors.append("Amount must be a positive whole number.")

        if invalid_currency.loc[index]:
            errors.append("Invalid currency code.")

        if invalid_reference.loc[index]:
            errors.append("External reference is required.")

        if invalid_date.loc[index]:
            errors.append("Invalid or future transaction date.")

        invalid_records.append({
            "firm_id": str(firm_id),
            "row": int(index) + 2,
            "errors": errors,
        })

    return (
        valid_df.to_dict(orient="records"),
        invalid_records,
    )


def create_ingestion_batch(
    db: Session,
    firm_id: UUID,
    user_id: UUID,
    valid_records: list,
    invalid_records: list,
):
    total_records = len(valid_records) + len(invalid_records)

    failed_rows = [
        {
            "row": record["row"],
            "errors": record["errors"],
        }
        for record in invalid_records
    ]

    batch = IngestionBatch(
        firm_id=firm_id,
        created_by=user_id,
        source=IngestionSource.SPREADSHEET,
        status=IngestionStatus.PENDING,
        total_records=total_records,
        processed_records=0,
        successful_records=0,
        failed_records=0,
        extra_data={
            "validation": {
                "message": "Spreadsheet validated successfully.",
                "valid_records": len(valid_records),
                "invalid_records": len(invalid_records),
            }
        },
        error_details={
            "failed_rows": failed_rows
        } if failed_rows else None,
    )

    db.add(batch)
    db.flush()

    return batch


def validate_client_ownership(
    db: Session,
    firm_id: UUID,
    records: list,
):
    if not records:
        return [], []

    client_ids = {
        UUID(str(record["client_id"]))
        for record in records
    }

    existing_client_ids = set(
        db.scalars(
            select(Client.client_id).where(
                Client.firm_id == firm_id,
                Client.client_id.in_(client_ids),
            )
        ).all()
    )

    valid_records = []
    invalid_records = []

    for index, record in enumerate(records):
        client_id = UUID(str(record["client_id"]))

        if client_id in existing_client_ids:
            valid_records.append(record)
        else:
            invalid_records.append({
                "row": record.get("row", index + 2),
                "errors": ["Client does not exist or does not belong to this firm."],
            })

    return valid_records, invalid_records

def create_transactions(
    db: Session,
    firm_id,
    user_id,
    batch_id,
    valid_records: list,
):
    if not valid_records:
        return []

    transaction_data = []

    for record in valid_records:
        transaction_data.append({
            "firm_id": firm_id,
            "client_id": record["client_id"],
            "batch_id": batch_id,
            "external_reference": record["external_reference"],
            "source_account_reference": record.get("source_account_reference"),
            "destination_account_reference": record.get("destination_account_reference"),
            "transaction_type": TransactionType(record["transaction_type"]),
            "amount": int(record["amount"]),
            "currency": record["currency"],
            "transaction_date": datetime.fromisoformat(
                record["transaction_date"].replace("Z", "+00:00")
            ),
            "status": TransactionStatus(record["status"]),
            "source": TransactionSource.SPREADSHEET,
            "description": record.get("description"),
            "created_by": user_id,
        })

    stmt = (
        insert(Transaction)
        .values(transaction_data)
        .on_conflict_do_nothing(
            constraint="uq_transactions_external_reference"
        )
        .returning(Transaction.transaction_id)
    )

    result = db.execute(stmt)

    return result.scalars().all()

def update_ingestion_batch(
    db: Session,
    batch: IngestionBatch,
    successful_records: int,
    failed_records: int,
    status: IngestionStatus,
):
    batch.processed_records = successful_records + failed_records
    batch.successful_records = successful_records
    batch.failed_records = failed_records
    batch.status = status
    batch.completed_at = datetime.now(timezone.utc)

    db.flush()

    return batch


def create_audit_log(
    db: Session,
    firm_id,
    user_id,
    batch_id,
    total_records: int,
    successful_records: int,
    failed_records: int,
):
    audit_log = AuditLog(
        firm_id=firm_id,
        actor_user_id=user_id,
        action=AuditAction.IMPORT,
        entity_type=AuditEntityType.INGESTION_BATCH,
        entity_id=batch_id,
        description="Spreadsheet transaction ingestion completed.",
        new_values={
            "source": "spreadsheet",
            "total_records": total_records,
            "successful_records": successful_records,
            "failed_records": failed_records,
            "batch_id": str(batch_id),
        },
    )

    db.add(audit_log)
    db.flush()

    return audit_log


def get_ingestion_batch_response(batch):
    return {
        "batch_id": str(batch.batch_id),
        "firm_id": str(batch.firm_id),
        "created_by": str(batch.created_by),
        "source": batch.source.value,
        "status": batch.status.value,
        "total_records": batch.total_records,
        "processed_records": batch.processed_records,
        "successful_records": batch.successful_records,
        "failed_records": batch.failed_records,
        "extra_data": batch.extra_data,
        "error_details": batch.error_details,
        "created_at": batch.created_at.isoformat() if batch.created_at else None,
    }

@router.post("/sheets")
def ingest_sheet(
    request: SheetIngestionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    firm_id = current_user.firm_id
    user_id = current_user.user_id

    df = fetch_spreadsheet(str(request.sheet_url))

    valid_records, invalid_records = validate_spreadsheet(
        df=df,
        firm_id=firm_id,
    )

    valid_records, invalid_client_records = validate_client_ownership(
        db=db,
        firm_id=firm_id,
        records=valid_records,
    )

    invalid_records.extend(invalid_client_records)

    batch = create_ingestion_batch(
        db=db,
        firm_id=firm_id,
        user_id= user_id,
        valid_records=valid_records,
        invalid_records=invalid_records,
    )

    batch_id = batch.batch_id
    # print("batch_id", batch_id)
    batch_data = get_ingestion_batch_response(batch)

    try:
        inserted_transaction_ids = create_transactions(
            db=db,
            firm_id=firm_id,
            user_id=user_id,
            batch_id=batch_id,
            valid_records=valid_records,
        )

        successful_records = len(inserted_transaction_ids)
        duplicate_records = len(valid_records) - successful_records
        failed_records = len(invalid_records)


        if successful_records == 0:
            status = IngestionStatus.FAILED
        elif failed_records > 0 or duplicate_records > 0:
            status = IngestionStatus.COMPLETED_WITH_ERRORS
        else:
            status = IngestionStatus.COMPLETED

        batch = update_ingestion_batch(
            db=db,
            batch=batch,
            successful_records=successful_records,
            failed_records=failed_records,
            status=status,
        )

        batch.processed_records = (
            successful_records + failed_records + duplicate_records
        )

        batch.extra_data = {
            **(batch.extra_data or {}),
            "duplicate_records": duplicate_records,
            "inserted_transaction_ids": [
                str(transaction_id)
                for transaction_id in inserted_transaction_ids
            ],
        }

        audit_log = create_audit_log(
            db=db,
            firm_id=firm_id,
            user_id=user_id,
            batch_id=batch_id,
            total_records=len(df),
            successful_records=successful_records,
            failed_records=failed_records,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "message": "Spreadsheet validated successfully.",
        "firm_id": str(firm_id),
        "user_id": str(user_id),
        "total_records": len(df),
        "successful_records": len(valid_records),
        "failed_records": len(invalid_records),
        "failed_rows": invalid_records,
    }
