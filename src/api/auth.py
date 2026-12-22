import os
from uuid import UUID
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from pwdlib import PasswordHash
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.libs.database import SessionLocal
from src.models.user import User
from src.models.firm import Firm


load_dotenv()

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)

password_hash = PasswordHash.recommended()

bearer_scheme = HTTPBearer(auto_error=False)

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from .env")


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: str
    firm_id: str


class CurrentUserResponse(BaseModel):
    user_id: str
    firm_id: str
    name: str
    email: str
    is_verified: bool
    status: str


def get_db():
    with SessionLocal() as db:
        yield db


def create_access_token(user_id: str, firm_id: str) -> str:
    now = datetime.now(timezone.utc)

    expires_at = now + timedelta(
        minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": user_id,
        "firm_id": firm_id,
        "iat": now,
        "exp": expires_at,
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "firm_id", "exp"]},
        )

        user_id = payload.get("sub")
        firm_id = payload.get("firm_id")

        if not isinstance(user_id, str) or not isinstance(firm_id, str):
            raise unauthorized

        user_uuid = UUID(user_id)
        firm_uuid = UUID(firm_id)

    except (jwt.PyJWTError, ValueError, TypeError):
        raise unauthorized

    # Find user belonging to the firm
    user = db.execute(
        select(User).where(
            User.user_id == user_uuid,
            User.firm_id == firm_uuid,
        )
    ).scalar_one_or_none()

    if not user:
        raise unauthorized

    if not user.is_verified or user.status.value != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is not active or verified.",
        )

    firm = db.execute(
        select(Firm).where(
            Firm.firm_id == firm_uuid
        )
    ).scalar_one_or_none()

    if not firm or firm.status.value != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Firm account is not active.",
        )

    return user


@router.post("/login", response_model=LoginResponse)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    email = request.email.strip().lower()

    user = db.execute(
        select(User).where(User.email == email)
    ).scalar_one_or_none()

    invalid_credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password.",
    )

    if not user:
        raise invalid_credentials

    if not password_hash.verify(
        request.password,
        user.password_hash,
    ):
        raise invalid_credentials

    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your account before logging in.",
        )

    if user.status.value != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is not active.",
        )

    firm = db.execute(
        select(Firm).where(
            Firm.firm_id == user.firm_id
        )
    ).scalar_one_or_none()

    if not firm or firm.status.value != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Firm account is not active.",
        )

    token = create_access_token(
        user_id=str(user.user_id),
        firm_id=str(user.firm_id),
    )

    return LoginResponse(
        access_token=token,
        expires_in=JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=str(user.user_id),
        firm_id=str(user.firm_id),
    )


@router.get("/me", response_model=CurrentUserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return CurrentUserResponse(
        user_id=str(current_user.user_id),
        firm_id=str(current_user.firm_id),
        name=current_user.name,
        email=current_user.email,
        is_verified=current_user.is_verified,
        status=current_user.status.value,
    )
