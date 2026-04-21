import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict

import jwt
from fastapi import HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    EMAIL_VERIFY_EXPIRE_MINUTES,
    JWT_ALGORITHM,
    JWT_SECRET,
    PASSWORD_PBKDF2_ITERATIONS,
    PASSWORD_RESET_EXPIRE_MINUTES,
)

bearer_scheme = HTTPBearer()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PASSWORD_PBKDF2_ITERATIONS,
    ).hex()
    return "{salt}${digest}".format(salt=salt, digest=password_hash)


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False

    calculated = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PASSWORD_PBKDF2_ITERATIONS,
    ).hex()
    return hmac.compare_digest(calculated, digest)


def _create_token(subject: str, token_type: str, expires_minutes: int) -> str:
    expire_at = datetime.utcnow() + timedelta(minutes=expires_minutes)
    payload = {
        "sub": subject,
        "type": token_type,
        "exp": expire_at,
        "iat": datetime.utcnow(),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _decode_token(token: str, expected_type: str) -> Dict[str, Any]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc

    if payload.get("type") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )
    return payload


def create_access_token(subject: str) -> str:
    return _create_token(subject, "access", ACCESS_TOKEN_EXPIRE_MINUTES)


def create_email_verify_token(subject: str) -> str:
    return _create_token(subject, "email_verify", EMAIL_VERIFY_EXPIRE_MINUTES)


def create_password_reset_token(subject: str) -> str:
    return _create_token(subject, "password_reset", PASSWORD_RESET_EXPIRE_MINUTES)


def decode_access_token(credentials: HTTPAuthorizationCredentials) -> Dict[str, Any]:
    return _decode_token(credentials.credentials, "access")


def decode_email_verify_token(token: str) -> Dict[str, Any]:
    return _decode_token(token, "email_verify")


def decode_password_reset_token(token: str) -> Dict[str, Any]:
    return _decode_token(token, "password_reset")

