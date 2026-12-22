import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum


from sqlalchemy import (
    String,
    Text,
    DateTime,
    Numeric,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    ForeignKeyConstraint,
    BigInteger,
    Enum as SQLAlchemyEnum,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.libs.database import Base


class TransactionType(str, Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    FEE = "fee"
    TRANSFER = "transfer"


class TransactionStatus(str, Enum):
    PENDING = "pending"
    POSTED = "posted"
    FAILED = "failed"
    REVERSED = "reversed"


class TransactionSource(str, Enum):
    MANUAL = "manual"
    CUSTODIAN = "custodian"
    SPREADSHEET = "spreadsheet"
    SYSTEM = "system"


class Transaction(Base):
    __tablename__ = "transactions"

    __table_args__ = (
        ForeignKeyConstraint(
            ["firm_id", "client_id"],
            ["clients.firm_id", "clients.client_id"],
            name="fk_transactions_firm_client",
        ),
        UniqueConstraint(
            "firm_id",
            "idempotency_key",
            name="uq_transactions_firm_idempotency",
        ),
        UniqueConstraint(
            "firm_id",
            "source",
            "external_reference",
            name="uq_transactions_external_reference",
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_transactions_positive_amount",
        ),
    )

    transaction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    firm_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("firms.firm_id"),
        nullable=False,
        index=True,
    )

    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ingestion_batches.batch_id"),
        nullable=True,
        index=True,
    )

    external_reference: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    source_account_reference: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    destination_account_reference: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    transaction_type: Mapped[TransactionType] = mapped_column(
        SQLAlchemyEnum(
            TransactionType,
            name="transaction_type",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
    )

    amount: Mapped[int] = mapped_column(
        BigInteger,
        CheckConstraint("amount > 0", name="ck_transactions_positive_amount"),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    transaction_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    status: Mapped[TransactionStatus] = mapped_column(
        SQLAlchemyEnum(
            TransactionStatus,
            name="transaction_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=TransactionStatus.PENDING,
        nullable=False,
        index=True,
    )

    source: Mapped[TransactionSource] = mapped_column(
        SQLAlchemyEnum(
            TransactionSource,
            name="transaction_source",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=TransactionSource.MANUAL,
        nullable=False,
    )

    idempotency_key: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    extra_data: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.user_id"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
