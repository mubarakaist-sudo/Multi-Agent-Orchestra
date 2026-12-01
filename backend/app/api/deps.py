"""FastAPI dependency injection utilities for Firebase ID-token authentication."""
import logging
from typing import Optional
from fastapi import HTTPException, Request, status

from app.core.firebase_admin import (
    FirebaseConfigError,
    FirebaseServiceError,
    verify_firebase_token,
)

logger = logging.getLogger(__name__)


def _extract_bearer_token(request: Request) -> Optional[str]:
    """Extracts the Bearer token from the Authorization header if present."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header:
        return None
    parts = auth_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        return None
    return parts[1].strip()


def _user_from_decoded_token(decoded: dict) -> dict:
    """Maps a verified Firebase ID token payload to the internal user dict."""
    uid = decoded["uid"]
    return {
        "_id": uid,
        "uid": uid,
        "email": decoded.get("email", ""),
        "is_email_verified": bool(decoded.get("email_verified", False)),
    }


async def get_optional_current_user(request: Request) -> Optional[dict]:
    """
    Extracts and verifies the Firebase ID token if an Authorization Bearer header
    is present. Returns None if no token is provided or verification fails.
    """
    token = _extract_bearer_token(request)
    if not token:
        return None
    try:
        decoded = verify_firebase_token(token)
        if not decoded.get("email_verified", False):
            return None
        return _user_from_decoded_token(decoded)
    except Exception:
        return None


async def get_current_user(request: Request) -> dict:
    """
    FastAPI dependency guarding protected endpoints.
    Requires a valid, non-expired, non-revoked Firebase ID token with a verified
    email address in `Authorization: Bearer <token>`.
    """
    token = _extract_bearer_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        decoded = verify_firebase_token(token)
    except FirebaseConfigError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not configured.",
        )
    except FirebaseServiceError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        )
    except Exception as exc:
        logger.warning("Firebase ID token verification failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or revoked authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not decoded.get("email_verified", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email address is not verified. Please verify your email and sign in again.",
        )

    return _user_from_decoded_token(decoded)
