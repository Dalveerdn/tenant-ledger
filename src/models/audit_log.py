import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    String,
    Text,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
    Index,
    Enum as SQLAlchemyEnum,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB, INET
from sqlalchemy.orm import Mapped, mapped_column

from src.libs.database import Base


class AuditAction(str, Enum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    POST = "post"
    REVERSE = "reverse"
    IMPORT = "import"
    EXPORT = "export"
    LOGIN = "login"
    LOGOUT = "logout"
    STATUS_CHANGE = "status_change"


class AuditEntityType(str, Enum):
    FIRM = "firm"
    USER = "user"
    CLIENT = "client"
    ACCOUNT = "account"
    TRANSACTION = "transaction"
    INGESTION_BATCH = "ingestion_batch"
    INGESTION_RECORD = "ingestion_record"
    LEDGER_ENTRY = "ledger_entry"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    __table_args__ = (
        UniqueConstraint(
            "firm_id",
            "audit_id",
            name="uq_audit_logs_firm_audit",
        ),

        ForeignKeyConstraint(
            ["firm_id", "actor_user_id"],
            ["users.firm_id", "users.user_id"],
            name="fk_audit_logs_firm_actor",
        ),

        Index(
            "ix_audit_logs_firm_created",
            "firm_id",
            "created_at",
        ),

        Index(
            "ix_audit_logs_entity",
            "firm_id",
            "entity_type",
            "entity_id",
        ),

        Index(
            "ix_audit_logs_actor",
            "firm_id",
            "actor_user_id",
        ),
    )

    audit_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    firm_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("firms.firm_id"),
        nullable=False,
    )

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    action: Mapped[AuditAction] = mapped_column(
        SQLAlchemyEnum(
            AuditAction,
            name="audit_action",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
    )

    entity_type: Mapped[AuditEntityType] = mapped_column(
        SQLAlchemyEnum(
            AuditEntityType,
            name="audit_entity_type",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    old_values: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    new_values: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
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
