import logging
from urllib.parse import quote
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.email_utils import send_email, smtp_is_configured
from app.models import User
from app.security import (
    bearer_scheme,
    create_access_token,
    create_email_verify_token,
    create_password_reset_token,
    decode_email_verify_token,
    decode_access_token,
    decode_password_reset_token,
    hash_password,
    verify_password,
)
from app.config import APP_BASE_URL, FRONTEND_URL


router = APIRouter(prefix="/users", tags=["users"])
logger = logging.getLogger(__name__)


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class VerifyEmailRequest(BaseModel):
    token: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    payload = decode_access_token(credentials)
    email = payload["sub"]
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email).first()


@router.post("/register")
def register_user(data: RegisterRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    if get_user_by_email(db, data.email):
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        is_verified=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    verification_token = create_email_verify_token(data.email)
    encoded_token = quote(verification_token, safe="")
    backend_verify_link = f"{APP_BASE_URL}/users/verify-email?token={encoded_token}"
    frontend_verify_link = f"{FRONTEND_URL}/verify-email?token={encoded_token}"

    if smtp_is_configured():
        logger.info("Verification email will be sent to %s", data.email)
        try:
            send_email(
                to_email=data.email,
                subject="Verify your email",
                body=(
                    f"Hi {data.name},\n\n"
                    "Thanks for registering. Please verify your email using the link below:\n\n"
                    f"{frontend_verify_link}\n\n"
                    "If you did not create this account, you can ignore this email."
                ),
            )
        except Exception:
            logger.exception("Failed to send verification email to %s", data.email)
    else:
        logger.warning("SMTP not configured; returning verification link in response for %s", data.email)

    return {
        "message": "User registered. Check your email to verify your account.",
        "frontend_verification_link": frontend_verify_link,
        "backend_verification_link": backend_verify_link,
    }


@router.post("/verify-email")
def verify_email(data: VerifyEmailRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    payload = decode_email_verify_token(data.token)
    email = payload["sub"]

    user = get_user_by_email(db, email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_verified = True
    db.add(user)
    db.commit()

    return {"message": "Email verified successfully"}


@router.get("/verify-email")
def verify_email_link(token: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    payload = decode_email_verify_token(token)
    email = payload["sub"]

    user = get_user_by_email(db, email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_verified = True
    db.add(user)
    db.commit()

    return {"message": "Email verified successfully"}


@router.post("/login")
def login_user(data: LoginRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    user = get_user_by_email(db, data.email)
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified")

    access_token = create_access_token(data.email)
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    user = get_user_by_email(db, data.email)
    if not user:
        # Avoid user enumeration: always return neutral response.
        return {"message": "If this email exists, a reset token has been generated"}

    reset_token = create_password_reset_token(data.email)
    encoded_token = quote(reset_token, safe="")
    backend_reset_link = f"{APP_BASE_URL}/users/reset-password?token={encoded_token}"
    frontend_reset_link = f"{FRONTEND_URL}/reset-password?token={encoded_token}"

    try:
        if smtp_is_configured():
            send_email(
                to_email=data.email,
                subject="Reset your password",
                body=(
                    f"Hi {user.name},\n\n"
                    "We received a request to reset your password. Use the link below to continue:\n\n"
                    f"{frontend_reset_link}\n\n"
                   
                    "If you did not request this, you can ignore this email."
                ),
            )
            logger.info("Password reset email sent to %s", data.email)
    except Exception:
        logger.exception("Failed to send password reset email to %s", data.email)

    return {
        "message": "If this email exists, a reset token has been generated",
        "frontend_reset_link": frontend_reset_link,
        "backend_reset_link": backend_reset_link,
    }


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    if len(data.new_password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters long",
        )

    payload = decode_password_reset_token(data.token)
    email = payload["sub"]

    user = get_user_by_email(db, email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.password_hash = hash_password(data.new_password)
    db.add(user)
    db.commit()

    return {"message": "Password reset successful"}


@router.get("/me")
def current_user(user: User = Depends(get_current_user)) -> Dict[str, Any]:
    return {"name": user.name, "email": user.email, "is_verified": bool(user.is_verified)}
