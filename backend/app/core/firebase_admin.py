"""Firebase Admin SDK initialization and ID-token verification."""
import json
import logging
import os
from typing import Any

import firebase_admin
from firebase_admin import auth as firebase_auth
from firebase_admin import credentials
from firebase_admin import exceptions as firebase_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.core.config import settings

logger = logging.getLogger(__name__)

_REQUIRED_SA_FIELDS = ("project_id", "client_email", "private_key")


class FirebaseConfigError(RuntimeError):
    """Raised when Firebase Admin server credentials are missing or invalid."""


class FirebaseServiceError(RuntimeError):
    """Raised when Firebase verification service is temporarily unavailable."""


def _parse_service_account_json(sa_json: str) -> dict[str, Any]:
    """Parses and validates FIREBASE_SERVICE_ACCOUNT_JSON without logging secrets."""
    try:
        sa_dict = json.loads(sa_json)
    except json.JSONDecodeError as exc:
        logger.error("FIREBASE_SERVICE_ACCOUNT_JSON is not valid JSON (line %s, col %s).", exc.lineno, exc.colno)
        raise FirebaseConfigError("Firebase server credentials are not valid JSON.") from exc

    if not isinstance(sa_dict, dict):
        logger.error("FIREBASE_SERVICE_ACCOUNT_JSON must be a JSON object.")
        raise FirebaseConfigError("Firebase server credentials must be a JSON object.")

    missing = [f for f in _REQUIRED_SA_FIELDS if not str(sa_dict.get(f, "")).strip()]
    if missing:
        logger.error("FIREBASE_SERVICE_ACCOUNT_JSON is missing required fields: %s", ", ".join(missing))
        raise FirebaseConfigError("Firebase server credentials are missing required fields.")

    # Normalize escaped newlines in private_key (common when pasted into Vercel env vars)
    if "\\n" in sa_dict["private_key"]:
        sa_dict["private_key"] = sa_dict["private_key"].replace("\\n", "\n")

    return sa_dict


def _ensure_firebase_app() -> firebase_admin.App:
    """Initializes the default Firebase Admin app once if not already initialized."""
    try:
        return firebase_admin.get_app()
    except ValueError:
        pass

    sa_json = (os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON") or settings.FIREBASE_SERVICE_ACCOUNT_JSON).strip()
    project_id = (os.getenv("FIREBASE_PROJECT_ID") or settings.FIREBASE_PROJECT_ID).strip()

    if sa_json:
        sa_dict = _parse_service_account_json(sa_json)
        try:
            cred = credentials.Certificate(sa_dict)
        except Exception as exc:
            logger.error("Invalid Firebase private key or certificate: %s", type(exc).__name__)
            raise FirebaseConfigError("Firebase private key or certificate is invalid.") from exc

        try:
            return firebase_admin.initialize_app(cred)
        except Exception as exc:
            logger.error("Firebase Admin SDK initialization failed: %s", type(exc).__name__)
            raise FirebaseConfigError("Firebase Admin SDK initialization failed.") from exc

    if os.getenv("VERCEL") == "1":
        logger.error("FIREBASE_SERVICE_ACCOUNT_JSON is missing in Vercel environment.")
        raise FirebaseConfigError("Firebase server credentials are not configured.")

    if not project_id:
        logger.error("Neither FIREBASE_SERVICE_ACCOUNT_JSON nor FIREBASE_PROJECT_ID is configured.")
        raise FirebaseConfigError("Firebase server credentials are not configured.")

    return firebase_admin.initialize_app(options={"projectId": project_id})


def verify_firebase_token(id_token: str) -> dict[str, Any]:
    """
    Cryptographically verifies a Firebase ID token.
    Uses firebase_admin (with check_revoked=True) when service-account credentials
    are configured, and google.oauth2.id_token.verify_firebase_token when only
    FIREBASE_PROJECT_ID is configured locally.
    Raises FirebaseConfigError, FirebaseServiceError, or ValueError/FirebaseAuthError.
    """
    sa_json = (os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON") or settings.FIREBASE_SERVICE_ACCOUNT_JSON).strip()
    project_id = (os.getenv("FIREBASE_PROJECT_ID") or settings.FIREBASE_PROJECT_ID).strip()

    if sa_json:
        _ensure_firebase_app()
        try:
            return firebase_auth.verify_id_token(id_token, check_revoked=True)
        except (
            firebase_auth.InvalidIdTokenError,
            firebase_auth.ExpiredIdTokenError,
            firebase_auth.RevokedIdTokenError,
            firebase_auth.UserDisabledError,
            ValueError,
        ):
            raise
        except firebase_exceptions.FirebaseError as exc:
            logger.error("Firebase verification service error: %s", type(exc).__name__)
            raise FirebaseServiceError("Firebase verification service is temporarily unavailable.") from exc

    if os.getenv("VERCEL") == "1":
        logger.error("FIREBASE_SERVICE_ACCOUNT_JSON is missing in Vercel environment.")
        raise FirebaseConfigError("Firebase server credentials are not configured.")

    if not project_id:
        logger.error("Neither FIREBASE_SERVICE_ACCOUNT_JSON nor FIREBASE_PROJECT_ID is configured.")
        raise FirebaseConfigError("Firebase server credentials are not configured.")

    decoded = google_id_token.verify_firebase_token(
        id_token, google_requests.Request(), audience=project_id
    )
    if "uid" not in decoded and "sub" in decoded:
        decoded["uid"] = decoded["sub"]
    return decoded
