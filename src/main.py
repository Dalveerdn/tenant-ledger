import logging
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI
from src.libs.database import connect_database, close_database

from src.api.auth import router as auth_router
from src.api.ingestion import router as ingestion_router
from src.api.transactions import router as transaction_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Tenant Ledger API...")
    connect_database()
    logger.info("Application started...")

    yield

    close_database()
    logger.info("Application shutdown completed.")


app = FastAPI(
    title="Tenant Ledger API",
    description="Multi-tenant financial ledger platform",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(auth_router)
app.include_router(ingestion_router)
app.include_router(transaction_router)

@app.get("/")
def root():
    return {"message": "Tenant Ledger system is running"}


if __name__ == "__main__":
    uvicorn.run(
        "src.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )