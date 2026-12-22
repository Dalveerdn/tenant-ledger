
from sqlalchemy import select

from src.libs.database import SessionLocal
from src.models.firm import Firm, FirmStatus


def create_firm():
    with SessionLocal() as db:
        email = "admin@northbridge.example"

        firm = db.execute(
            select(Firm).where(Firm.email == email)
        ).scalar_one_or_none()

        if firm:
            print("Firm already exists.")
        else:
            firm = Firm(
                name="Northbridge Advisory",
                email=email,
                phone="+1-416-555-0142",
                is_verified=True,
                address="100 King Street West",
                city="Toronto",
                country="Canada",
                postal_code="M5X 1A9",
                website="https://northbridge.example",
                leaders={
                    "primary_contact": "John Smith",
                    "designation": "Managing Director",
                },
                extra_data={
                    "industry": "Financial Advisory",
                    "firm_type": "Investment Advisory",
                    "description": "Demo advisory firm for Tenant Ledger",
                },
                status=FirmStatus.ACTIVE,
            )

            db.add(firm)
            db.commit()
            db.refresh(firm)

            print("Firm created successfully!")

        print("\n========== FIRM DETAILS ==========")
        print(f"Firm ID:       {firm.firm_id}")
        print(f"Name:          {firm.name}")
        print(f"Email:         {firm.email}")
        print(f"Phone:         {firm.phone}")
        print(f"Verified:      {firm.is_verified}")
        print(f"Address:       {firm.address}")
        print(f"City:          {firm.city}")
        print(f"Country:       {firm.country}")
        print(f"Postal Code:   {firm.postal_code}")
        print(f"Website:       {firm.website}")
        print(f"Leaders:       {firm.leaders}")
        print(f"Extra Data:    {firm.extra_data}")
        print(f"Status:        {firm.status.value}")
        print(f"Created At:    {firm.created_at}")
        print(f"Updated At:    {firm.updated_at}")
        print("==================================\n")


if __name__ == "__main__":
    create_firm()
