
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func, case, and_
from sqlalchemy.orm import Session

from src.libs.database import SessionLocal
from src.api.auth import get_current_user
from src.models.user import User
from src.models.transaction import (
    Transaction,
    TransactionType,
    TransactionStatus,
)


router = APIRouter(
    prefix="/api/transactions",
    tags=["Transactions"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/monthly-summary")
def get_monthly_summary(
    client_id: UUID,
    month: str,
    year: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Get firm ID from authenticated JWT.
    firm_id = current_user.firm_id

    # Validate month name.
    try:
        month_number = datetime.strptime(month.strip(), "%B").month
    except ValueError:
        try:
            month_number = datetime.strptime(month.strip(), "%b").month
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid month. Use January or Jan format.",
            )

    # Validate year.
    if year < 1 or year > 9998:
        raise HTTPException(
            status_code=400,
            detail="Invalid year.",
        )

    start_date = datetime(
        year, month_number, 1, tzinfo=timezone.utc
    )

    if month_number == 12:
        end_date = datetime(
            year + 1, 1, 1, tzinfo=timezone.utc
        )
    else:
        end_date = datetime(
            year, month_number + 1, 1, tzinfo=timezone.utc
        )

    # Calculate monthly totals and opening balance per currency.
    query = (
        select(
            Transaction.currency,

            func.sum(
                case(
                    (
                        and_(
                            Transaction.transaction_date >= start_date,
                            Transaction.transaction_type == TransactionType.DEPOSIT,
                        ),
                        Transaction.amount,
                    ),
                    else_=0,
                )
            ).label("total_deposits"),

            func.sum(
                case(
                    (
                        and_(
                            Transaction.transaction_date >= start_date,
                            Transaction.transaction_type == TransactionType.WITHDRAWAL,
                        ),
                        Transaction.amount,
                    ),
                    else_=0,
                )
            ).label("total_withdrawals"),

            func.sum(
                case(
                    (
                        and_(
                            Transaction.transaction_date >= start_date,
                            Transaction.transaction_type == TransactionType.FEE,
                        ),
                        Transaction.amount,
                    ),
                    else_=0,
                )
            ).label("total_fees"),

            func.sum(
                case(
                    (
                        and_(
                            Transaction.transaction_date >= start_date,
                            Transaction.transaction_type == TransactionType.TRANSFER,
                        ),
                        Transaction.amount,
                    ),
                    else_=0,
                )
            ).label("total_transfers"),

            func.sum(
                case(
                    (
                        Transaction.transaction_date < start_date,
                        case(
                            (
                                Transaction.transaction_type == TransactionType.DEPOSIT,
                                Transaction.amount,
                            ),
                            (
                                Transaction.transaction_type.in_([
                                    TransactionType.WITHDRAWAL,
                                    TransactionType.FEE,
                                ]),
                                -Transaction.amount,
                            ),
                            else_=0,
                        ),
                    ),
                    else_=0,
                )
            ).label("opening_balance"),
        )
        .where(
            Transaction.firm_id == firm_id,
            Transaction.client_id == client_id,
            Transaction.status == TransactionStatus.POSTED,
            Transaction.transaction_date < end_date,
        )
        .group_by(Transaction.currency)
    )

    results = db.execute(query).all()

    summary = []

    for row in results:
        deposits = int(row.total_deposits or 0)
        withdrawals = int(row.total_withdrawals or 0)
        fees = int(row.total_fees or 0)
        transfers = int(row.total_transfers or 0)
        opening_balance = int(row.opening_balance or 0)

        net_change = deposits - withdrawals - fees
        closing_balance = opening_balance + net_change

        summary.append({
            "currency": row.currency,
            "opening_balance": opening_balance,
            "total_deposits": deposits,
            "total_withdrawals": withdrawals,
            "total_fees": fees,
            "total_transfers": transfers,
            "net_change": net_change,
            "closing_balance": closing_balance,
        })

    return {
        "month": start_date.strftime("%B"),
        "year": year,
        "summary": summary,
    }
