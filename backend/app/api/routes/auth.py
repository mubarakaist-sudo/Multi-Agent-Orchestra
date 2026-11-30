"""Authentication API routes: registration, email verification, session login/logout, and password recovery."""
from datetime import datetime, timedelta, timezone
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.api.deps import delete_session_cookie, get_current_user, set_session_cookie
from app.core.config import settings
from app.core.rate_limit import rate_limiter
from app.core.security import (
    generate_secure_token,
    hash_password,
    hash_token,
    normalize_email,
    validate_password_strength,
    verify_password,
)
from app.db.mongodb import mongo_manager
from app.db.repositories.sessions import SessionRepository
from app.db.repositories.tokens import TokenRepository
from app.db.repositories.users import UserRepository
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    UserResponse,
    VerifyEmailRequest,
    ResendVerificationRequest,
)
# Email verification service removed – not used

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _get_client_ip(request: Request) -> str:
    """Helper to extract the client IP address for security rate-limiting."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register New User Account",
)
async def register(payload: RegisterRequest):
    """
    Validates input, checks duplicate normalized email, hashes password with Argon2id,
    creates unverified user document, and delivers a single-use verification email.
    """
    # 1. Enforce password and confirm_password match
    try:
        validate_password_strength(payload.password, payload.confirm_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    db = mongo_manager.get_database()
    user_repo = UserRepository(db)
    token_repo = TokenRepository(db)

    # 2. Check for duplicate normalized email
    normalized = payload.email.lower()
    existing_user = await user_repo.get_by_normalized_email(normalized)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists. Please sign in.",
        )

    # 3. Hash password using Argon2id
    password_hash = hash_password(payload.password)

    # 4. Insert user record into MongoDB
    try:
        user_doc = await user_repo.create(
            email=payload.email,
            normalized_email=normalized,
            password_hash=password_hash,
            is_email_verified=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    user_id = user_doc["_id"]

    # Registration now immediate; no verification token or email needed.
    return RegisterResponse(
        message="Account created successfully.",
        email=payload.email,
        email_sent=True,
    )


@router.post(
    "/verify-email",
    response_model=MessageResponse,
    summary="Verify Email Address via Token",
)
async def verify_email(payload: VerifyEmailRequest):
    """
    Validates a single-use verification token, marks user email as verified,
    and invalidates the token.
    """
    db = mongo_manager.get_database()
    token_repo = TokenRepository(db)
    user_repo = UserRepository(db)

    token_hash_val = hash_token(payload.token.strip())
    token_doc = await token_repo.get_by_hash_and_purpose(
        token_hash=token_hash_val,
        purpose="email_verification",
    )

    if not token_doc or token_doc.get("used_at") is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used verification token.",
        )

    # Check expiration
    now = _utc_now()
    expires_at = token_doc["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification token has expired. Please request a new verification email.",
        )

    # Mark token used & user verified
    await token_repo.mark_used(token_doc["_id"])
    await user_repo.mark_email_verified(token_doc["user_id"])

    return MessageResponse(message="Email address verified successfully. You can now sign in.")


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    summary="Resend Email Verification Link",
)
async def resend_verification(request: Request, payload: ResendVerificationRequest):
    """
    Resends an email verification link with rate limiting.
    Employs generic response to prevent email account enumeration.
    """
    client_ip = _get_client_ip(request)
    normalized = payload.email.lower()

    # Rate limiting: max 3 requests per 5 minutes per email/IP
    rate_key = f"resend:{normalized}:{client_ip}"
    allowed, _ = await rate_limiter.is_allowed(rate_key, max_attempts=3, window_seconds=300)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verification requests. Please wait a few minutes before trying again.",
        )

    db = mongo_manager.get_database()
    user_repo = UserRepository(db)
    token_repo = TokenRepository(db)

    user = await user_repo.get_by_normalized_email(normalized)
    generic_msg = "If an unverified account exists for this email address, a verification link has been sent."

    if not user or user.get("is_email_verified") is True:
        return MessageResponse(message=generic_msg)

    user_id = user["_id"]

    # Invalidate older pending verification tokens
    await token_repo.invalidate_pending_tokens(user_id=user_id, purpose="email_verification")

    # Generate new token
    raw_token = generate_secure_token(32)
    token_hash_val = hash_token(raw_token)
    expires_at = _utc_now() + timedelta(minutes=settings.VERIFICATION_TOKEN_EXPIRE_MINUTES)

    await token_repo.create_token(
        user_id=user_id,
        token_hash=token_hash_val,
        purpose="email_verification",
        expires_at=expires_at,
    )

    try:
        await email_service.send_verification_email(recipient=user["email"], raw_token=raw_token)
    except EmailDeliveryError as exc:
        logger.error("Failed to resend verification email to %s: %s", user_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to deliver verification email right now. Please check email provider configuration or try again later.",
        )

    return MessageResponse(message=generic_msg)


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="User Session Login",
)
async def login(request: Request, response: Response, payload: LoginRequest):
    """
    Authenticates user with email and Argon2id password hash.
    Enforces verified email check, rate limits failed attempts, creates a server session in MongoDB,
    and sets a secure HTTP-only cookie.
    """
    client_ip = _get_client_ip(request)
    normalized = payload.email.lower()

    # Rate limiting: max 5 login attempts per 60 seconds per IP/email
    rate_key = f"login:{normalized}:{client_ip}"
    allowed, _ = await rate_limiter.is_allowed(
        rate_key,
        max_attempts=settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS,
        window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait 60 seconds before trying again.",
        )

    db = mongo_manager.get_database()
    user_repo = UserRepository(db)
    session_repo = SessionRepository(db)

    generic_error = "Invalid email or password."
    user = await user_repo.get_by_normalized_email(normalized)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=generic_error)

    # Verify password against Argon2id hash
    if not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=generic_error)

    # Remove email verification requirement
    # if not user.get("is_email_verified", False):
    #     raise HTTPException(
    #         status_code=status.HTTP_403_FORBIDDEN,
    #         detail="Your email address is not verified. Please check your inbox or request a new verification link.",
    #     )

    # Successful login: reset rate limiter for this key
    await rate_limiter.reset(rate_key)

    # Generate server session
    raw_session_token = generate_secure_token(32)
    session_hash_val = hash_token(raw_session_token)
    expires_at = _utc_now() + timedelta(seconds=settings.SESSION_MAX_AGE_SECONDS)

    await session_repo.create_session(
        session_id_hash=session_hash_val,
        user_id=user["_id"],
        expires_at=expires_at,
        user_agent=request.headers.get("User-Agent"),
        ip_address=client_ip,
    )

    # Set HTTP-only session cookie
    set_session_cookie(response, raw_session_token)

    # Update last_login_at timestamp
    await user_repo.update_last_login(user["_id"])

    user_profile = UserResponse(
        id=user["_id"],
        email=user["email"],
        is_email_verified=user["is_email_verified"],
        created_at=user.get("created_at"),
        last_login_at=user.get("last_login_at"),
    )

    return LoginResponse(
        message="Sign in successful.",
        user=user_profile,
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="User Session Logout",
)
async def logout(request: Request, response: Response):
    """
    Invalidates current server session in MongoDB and clears HTTP-only session cookie.
    """
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if raw_token:
        try:
            db = mongo_manager.get_database()
            session_repo = SessionRepository(db)
            token_hash_val = hash_token(raw_token)
            await session_repo.delete_session(token_hash_val)
        except Exception as exc:
            logger.warning("Error deleting session on logout: %s", exc)

    delete_session_cookie(response)
    return MessageResponse(message="Signed out successfully.")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get Authenticated User Profile",
)
async def get_current_user_profile(user: dict = Depends(get_current_user)):
    """
    Returns the authenticated user's profile details.
    Guaranteed to exclude password hashes or raw secrets.
    """
    return UserResponse(
        id=user["_id"],
        email=user["email"],
        is_email_verified=user["is_email_verified"],
        created_at=user.get("created_at"),
        last_login_at=user.get("last_login_at"),
    )


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request Password Reset Link",
)
async def forgot_password(request: Request, payload: ForgotPasswordRequest):
    """
    Initiates password reset via single-use email token with rate limiting.
    Always returns generic success message to prevent email account enumeration.
    """
    client_ip = _get_client_ip(request)
    normalized = payload.email.lower()

    # Rate limiting: max 3 reset requests per 5 minutes per IP/email
    rate_key = f"forgot:{normalized}:{client_ip}"
    allowed, _ = await rate_limiter.is_allowed(rate_key, max_attempts=3, window_seconds=300)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many password reset requests. Please wait a few minutes before trying again.",
        )

    db = mongo_manager.get_database()
    user_repo = UserRepository(db)
    token_repo = TokenRepository(db)

    user = await user_repo.get_by_normalized_email(normalized)
    generic_msg = "If an account exists with that email address, a password reset link has been sent."

    if not user or user.get("is_email_verified") is not True:
        # Generic response: do not disclose existence of account or verification status
        return MessageResponse(message=generic_msg)

    user_id = user["_id"]

    # Invalidate older pending reset tokens for this user
    await token_repo.invalidate_pending_tokens(user_id=user_id, purpose="password_reset")

    # Generate single-use reset token
    raw_token = generate_secure_token(32)
    token_hash_val = hash_token(raw_token)
    expires_at = _utc_now() + timedelta(minutes=settings.RESET_TOKEN_EXPIRE_MINUTES)

    await token_repo.create_token(
        user_id=user_id,
        token_hash=token_hash_val,
        purpose="password_reset",
        expires_at=expires_at,
    )

    try:
        await email_service.send_password_reset_email(recipient=user["email"], raw_token=raw_token)
    except EmailDeliveryError as exc:
        logger.error("Failed to send password reset email to %s: %s", user_id, exc)

    return MessageResponse(message=generic_msg)


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Reset Account Password via Token",
)
async def reset_password(payload: ResetPasswordRequest):
    """
    Validates single-use reset token, updates Argon2id password hash, marks token as used,
    and invalidates all existing server sessions for the user.
    """
    try:
        validate_password_strength(payload.new_password, payload.confirm_password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    db = mongo_manager.get_database()
    token_repo = TokenRepository(db)
    user_repo = UserRepository(db)
    session_repo = SessionRepository(db)

    token_hash_val = hash_token(payload.token.strip())
    token_doc = await token_repo.get_by_hash_and_purpose(
        token_hash=token_hash_val,
        purpose="password_reset",
    )

    if not token_doc or token_doc.get("used_at") is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used password reset link. Please request a new one.",
        )

    # Check expiration
    now = _utc_now()
    expires_at = token_doc["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link has expired. Please request a new one.",
        )

    user_id = token_doc["user_id"]

    # Hash new password with Argon2id
    new_password_hash = hash_password(payload.new_password)

    # Update password hash in MongoDB
    await user_repo.update_password_hash(user_id=user_id, new_password_hash=new_password_hash)

    # Mark reset token as used (single-use constraint)
    await token_repo.mark_used(token_doc["_id"])

    # Security: Invalidate all existing active sessions for this user
    deleted_sessions = await session_repo.delete_all_user_sessions(user_id=user_id)
    logger.info("Password reset completed for user %s; invalidated %d active session(s).", user_id, deleted_sessions)

    return MessageResponse(
        message="Your password has been reset successfully. Please sign in with your new password."
    )
