import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
    CheckConstraint,
    Index,
    Enum as SQLAlchemyEnum,
    text,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.libs.database import Base


class IngestionSource(str, Enum):
    BANK = "bank"
    CUSTODIAN = "custodian"
    SPREADSHEET = "spreadsheet"
    API = "api"


class IngestionStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"
    CANCELLED = "cancelled"


class IngestionBatch(Base):
    __tablename__ = "ingestion_batches"

    __table_args__ = (
        UniqueConstraint(
            "firm_id",
            "batch_id",
            name="uq_ingestion_batches_firm_batch",
        ),

        ForeignKeyConstraint(
            ["firm_id", "created_by"],
            ["users.firm_id", "users.user_id"],
            name="fk_ingestion_batches_firm_creator",
        ),

        UniqueConstraint(
            "firm_id",
            "source",
            "file_checksum",
            name="uq_ingestion_batches_file_checksum",
        ),

        CheckConstraint(
            "total_records >= 0",
            name="ck_ingestion_total_records_nonnegative",
        ),
        CheckConstraint(
            "processed_records >= 0",
            name="ck_ingestion_processed_records_nonnegative",
        ),
        CheckConstraint(
            "successful_records >= 0",
            name="ck_ingestion_successful_records_nonnegative",
        ),
        CheckConstraint(
            "failed_records >= 0",
            name="ck_ingestion_failed_records_nonnegative",
        ),
        CheckConstraint(
            "processed_records <= total_records",
            name="ck_ingestion_processed_not_exceed_total",
        ),
        CheckConstraint(
            "successful_records + failed_records = processed_records",
            name="ck_ingestion_processed_results_match",
        ),

        Index(
            "ix_ingestion_batches_firm_created",
            "firm_id",
            "created_at",
        ),
        Index(
            "ix_ingestion_batches_firm_status_created",
            "firm_id",
            "status",
            "created_at",
        ),
    )

    batch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    firm_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("firms.firm_id"),
        nullable=False,
    )

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    source: Mapped[IngestionSource] = mapped_column(
        SQLAlchemyEnum(
            IngestionSource,
            name="ingestion_source",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
    )

    status: Mapped[IngestionStatus] = mapped_column(
        SQLAlchemyEnum(
            IngestionStatus,
            name="ingestion_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=IngestionStatus.PENDING,
        server_default=text("'pending'"),
        nullable=False,
    )

    file_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    file_checksum: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    total_records: Mapped[int] = mapped_column(
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    processed_records: Mapped[int] = mapped_column(
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    successful_records: Mapped[int] = mapped_column(
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    failed_records: Mapped[int] = mapped_column(
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    error_details: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    extra_data: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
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
