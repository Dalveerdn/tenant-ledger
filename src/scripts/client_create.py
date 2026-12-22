
from uuid import UUID

from dotenv import load_dotenv
from sqlalchemy import select

from src.libs.database import SessionLocal
from src.models.client import Client, ClientStatus
from src.models.firm import Firm, FirmStatus


load_dotenv()


def create_client():
    firm_id = UUID("08329ee6-a009-4ab5-8d9c-2f3e6399711f")

    name = "Alice Johnson"
    email = "alice.johnson@example.com"
    contact = "+919876543210"

    with SessionLocal() as db:

        # Verify firm exists
        firm = db.execute(
            select(Firm).where(Firm.firm_id == firm_id)
        ).scalar_one_or_none()

        if not firm:
            raise ValueError("Firm not found.")

        if firm.status != FirmStatus.ACTIVE:
            raise ValueError("Firm is not active.")

        # Check existing client within this firm
        existing_client = db.execute(
            select(Client).where(
                Client.firm_id == firm_id,
                Client.email == email.lower(),
            )
        ).scalar_one_or_none()

        if existing_client:
            print("Client already exists.")
            print(f"Client ID: {existing_client.client_id}")
            print(f"Name: {existing_client.name}")
            print(f"Email: {existing_client.email}")
            return

        # Create client
        client = Client(
            firm_id=firm_id,
            name=name,
            email=email.lower(),
            contact=contact,
            status=ClientStatus.ACTIVE,
            extra_data={
                "client_type": "individual",
                "source": "seed",
            },
        )

        db.add(client)
        db.commit()
        db.refresh(client)

        print("\nClient created successfully!")
        print("---------------------------")
        print(f"Client ID: {client.client_id}")
        print(f"Firm ID: {client.firm_id}")
        print(f"Name: {client.name}")
        print(f"Email: {client.email}")
        print(f"Contact: {client.contact}")
        print(f"Status: {client.status.value}")


if __name__ == "__main__":
    create_client()