"""Cryptographic security utilities: Argon2id password hashing, token generation, and email normalization."""
import hashlib
import logging
import secrets
from typing import Optional
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from email_validator import validate_email, EmailNotValidError

logger = logging.getLogger(__name__)

# Argon2id password hasher with RFC 9106 recommended parameters
# m=65536 (64 MiB memory), t=3 iterations, p=4 parallelism
_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)


def hash_password(plain_password: str) -> str:
    """
    Hashes a plain-text password using Argon2id.
    Never logs or persists the plain password.
    """
    if not plain_password:
        raise ValueError("Password cannot be empty.")
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """
    Verifies a plain-text password against an Argon2id hash.
    Returns True if valid, False otherwise without raising.
    """
    if not plain_password or not password_hash:
        return False
    try:
        return _hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
    except Exception as exc:
        logger.error("Unexpected error during password verification: %s", exc)
        return False


def generate_secure_token(length_bytes: int = 32) -> str:
    """
    Generates a cryptographically secure, unpredictable random URL-safe token.
    Used for email verification tokens, password reset tokens, and session identifiers.
    """
    return secrets.token_urlsafe(length_bytes)


def hash_token(raw_token: str) -> str:
    """
    Computes a cryptographic SHA-256 hash of a raw token.
    Only the token hash is stored in MongoDB, ensuring tokens cannot be leaked from database dumps.
    """
    if not raw_token:
        raise ValueError("Token cannot be empty.")
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def normalize_email(email: str) -> str:
    """
    Validates and normalizes an email address.
    - Strips whitespace
    - Validates syntax according to RFC standards
    - Normalizes domain to lowercase
    Raises ValueError on invalid syntax.
    """
    if not email or not email.strip():
        raise ValueError("Email address cannot be empty.")
    
    try:
        # check_deliverability=False avoids blocking on DNS lookups during validation
        valid = validate_email(email.strip(), check_deliverability=False)
        return valid.normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError(f"Invalid email address: {exc}") from exc


def validate_password_strength(password: str, confirm_password: Optional[str] = None) -> None:
    """
    Enforces password complexity and matching constraints:
    - Minimum 9 characters (strictly more than 8 characters)
    - Maximum 128 characters (prevents computational DoS during Argon2 hashing)
    - Passwords must match if confirm_password is provided.
    Raises ValueError on validation failure.
    """
    if not password:
        raise ValueError("Password is required and cannot be empty.")
    
    if len(password) < 9:
        raise ValueError("Password must contain at least 9 characters (more than 8 characters).")
        
    if len(password) > 128:
        raise ValueError("Password is too long (maximum 128 characters).")

    if confirm_password is not None and password != confirm_password:
        raise ValueError("Password and confirmation password do not match.")
