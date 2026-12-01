"""Firebase Admin SDK initialization and ID-token verification."""
import json
import logging
import os
from typing import Any

import firebase_admin
from firebase_admin import auth as firebase_auth
from firebase_admin import credentials
from firebase_admin import exceptions as firebase_exceptions

logger = logging.getLogger(__name__)


class FirebaseConfigError(RuntimeError):
    """Raised when Firebase Admin server credentials are missing or invalid."""


class FirebaseServiceError(RuntimeError):
    """Raised when Firebase verification service is temporarily unavailable."""


def _ensure_firebase_app() -> firebase_admin.App:
    """Initializes the default Firebase Admin app once if not already initialized."""
    try:
        return firebase_admin.get_app()
    except ValueError:
        pass

    sa_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    project_id = os.getenv("FIREBASE_PROJECT_ID", "").strip()

    if sa_json:
        try:
            cred = credentials.Certificate(json.loads(sa_json))
            return firebase_admin.initialize_app(cred)
        except Exception as exc:
            logger.error("Invalid FIREBASE_SERVICE_ACCOUNT_JSON configuration: %s", type(exc).__name__)
            raise FirebaseConfigError("Firebase server credentials are misconfigured.") from exc

    if os.getenv("VERCEL") == "1":
        logger.error("FIREBASE_SERVICE_ACCOUNT_JSON is not configured in Vercel production.")
        raise FirebaseConfigError("Firebase server credentials are not configured.")

    if not project_id:
        logger.error("Neither FIREBASE_SERVICE_ACCOUNT_JSON nor FIREBASE_PROJECT_ID is configured.")
        raise FirebaseConfigError("Firebase server credentials are not configured.")

    return firebase_admin.initialize_app(options={"projectId": project_id})


def verify_firebase_token(id_token: str) -> dict[str, Any]:
    """
    Cryptographically verifies a Firebase ID token using Firebase Admin SDK.
    Checks signature, expiration, and revocation status.
    Raises FirebaseConfigError, FirebaseServiceError, or ValueError/FirebaseAuthError.
    """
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
