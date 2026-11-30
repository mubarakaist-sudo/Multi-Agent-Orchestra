"""FastAPI dependency injection utilities for authentication, sessions, and database access."""
from datetime import datetime, timezone
import logging
from typing import Optional
from fastapi import Depends, HTTPException, Request, Response, status

from app.core.config import settings
from app.core.security import hash_token
from app.db.mongodb import mongo_manager
from app.db.repositories.sessions import SessionRepository
from app.db.repositories.users import UserRepository

logger = logging.getLogger(__name__)


def set_session_cookie(response: Response, raw_session_token: str) -> None:
    """Sets a secure, HTTP-only session cookie on the response."""
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=raw_session_token,
        max_age=settings.SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        secure=settings.SESSION_COOKIE_SECURE,
        path="/",
    )


def delete_session_cookie(response: Response) -> None:
    """Clears the session cookie on logout or session invalidation."""
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        path="/",
        samesite=settings.SESSION_COOKIE_SAMESITE,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
    )


async def get_optional_current_user(request: Request) -> Optional[dict]:
    """
    Extracts the authenticated user from the HTTP-only session cookie if present and valid.
    Returns None if unauthenticated without raising an exception.
    """
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not raw_token:
        return None

    try:
        db = mongo_manager.get_database()
    except Exception:
        return None

    session_repo = SessionRepository(db)
    user_repo = UserRepository(db)

    token_hash = hash_token(raw_token)
    session = await session_repo.get_session(token_hash)
    if not session:
        return None

    # Asynchronously touch session to update last_accessed_at
    await session_repo.touch_session(token_hash)

    user = await user_repo.get_by_id(session["user_id"])
    return user


async def get_current_user(request: Request) -> dict:
    """
    FastAPI dependency guarding protected endpoints.
    Enforces that a valid, active server-side session exists and resolves the user record.
    Raises 401 Unauthorized if unauthenticated or session has expired.
    """
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )

    try:
        db = mongo_manager.get_database()
    except Exception as exc:
        logger.error("Failed to acquire database connection: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service temporarily unavailable.",
        )

    session_repo = SessionRepository(db)
    user_repo = UserRepository(db)

    token_hash = hash_token(raw_token)
    session = await session_repo.get_session(token_hash)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired or is invalid. Please sign in again.",
        )

    await session_repo.touch_session(token_hash)

    user = await user_repo.get_by_id(session["user_id"])
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account no longer exists. Please register again.",
        )

    return user
