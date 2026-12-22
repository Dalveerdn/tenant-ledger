
import os
from uuid import UUID

from dotenv import load_dotenv
from pwdlib import PasswordHash
from sqlalchemy import select

from src.libs.database import SessionLocal
from src.models.user import User, UserStatus
from src.models.firm import Firm, FirmStatus


load_dotenv()

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def create_user():
    firm_id = UUID("08329ee6-a009-4ab5-8d9c-2f3e6399711f")

    name = "John Smith"
    email = "john.smith@northbridge.example"
    password = os.getenv("SEED_USER_PASSWORD")

    if not password:
        raise RuntimeError("SEED_USER_PASSWORD is missing from .env")

    with SessionLocal() as db:

        # Verify firm exists
        firm = db.execute(
            select(Firm).where(Firm.firm_id == firm_id)
        ).scalar_one_or_none()

        if not firm:
            raise ValueError("Firm not found.")

        if firm.status != FirmStatus.ACTIVE:
            raise ValueError("Firm is not active.")

        # Check existing user
        existing_user = db.execute(
            select(User).where(User.email == email.lower())
        ).scalar_one_or_none()

        if existing_user:
            print("User already exists.")
            print(f"User ID: {existing_user.user_id}")
            print(f"Email: {existing_user.email}")
            return

        # Hash password
        hashed_password = hash_password(password)

        user = User(
            firm_id=firm_id,
            name=name,
            email=email.lower(),
            password_hash=hashed_password,
            is_verified=True,
            status=UserStatus.ACTIVE,
            extra_data={
                "account_type": "owner",
                "designation": "Managing Director",
            },
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        print("\nUser created successfully!")
        print("-------------------------")
        print(f"User ID: {user.user_id}")
        print(f"Firm ID: {user.firm_id}")
        print(f"Name: {user.name}")
        print(f"Email: {user.email}")
        print(f"Status: {user.status.value}")
        print(f"Verified: {user.is_verified}")
        print("Password: Argon2 hashed successfully.")


if __name__ == "__main__":
    create_user()
