
from src.libs.database import engine, Base

# Import every model so SQLAlchemy registers its tables.
from src.models.firm import Firm
from src.models.user import User
from src.models.client import Client
from src.models.transaction import Transaction
from src.models.ingestion_batch import IngestionBatch
from src.models.audit_log import AuditLog

# Add Account, IngestionRecord and LedgerEntry when those models exist.


def initialize_database():
    print("Creating database tables...")

    Base.metadata.create_all(bind=engine)

    print("Database tables created successfully!")


if __name__ == "__main__":
    initialize_database()
