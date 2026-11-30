"""Pydantic schemas for authentication requests, responses, and session payloads."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator
from app.core.security import normalize_email, validate_password_strength


class RegisterRequest(BaseModel):
    """Payload for user account registration."""

    email: str = Field(..., description="User email address")
    password: str = Field(..., description="Account password (min 9 characters)")
    confirm_password: str = Field(..., description="Password confirmation")

    @field_validator("email")
    @classmethod
    def validate_and_normalize_email(cls, v: str) -> str:
        return normalize_email(v)

    @field_validator("password")
    @classmethod
    def validate_password_length(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class RegisterResponse(BaseModel):
    """Response returned upon successful registration."""

    message: str
    email: str
    email_sent: bool


class VerifyEmailRequest(BaseModel):
    """Payload for email address verification."""

    token: str = Field(..., min_length=1, description="Single-use verification token from email")


class ResendVerificationRequest(BaseModel):
    """Payload for requesting a new email verification link."""

    email: str = Field(..., description="User email address")

    @field_validator("email")
    @classmethod
    def validate_and_normalize_email(cls, v: str) -> str:
        return normalize_email(v)


class LoginRequest(BaseModel):
    """Payload for account authentication."""

    email: str = Field(..., description="Registered email address")
    password: str = Field(..., description="Account password")

    @field_validator("email")
    @classmethod
    def validate_and_normalize_email(cls, v: str) -> str:
        return normalize_email(v)


class UserResponse(BaseModel):
    """Public user profile data returned to frontend (strictly excludes password hashes)."""

    id: str
    email: str
    is_email_verified: bool
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None


class LoginResponse(BaseModel):
    """Response returned upon successful login."""

    message: str
    user: UserResponse


class ForgotPasswordRequest(BaseModel):
    """Payload for requesting a password reset email."""

    email: str = Field(..., description="Registered email address")

    @field_validator("email")
    @classmethod
    def validate_and_normalize_email(cls, v: str) -> str:
        return normalize_email(v)


class ResetPasswordRequest(BaseModel):
    """Payload for resetting an account password."""

    token: str = Field(..., min_length=1, description="Single-use password reset token")
    new_password: str = Field(..., description="New password (minimum 9 characters)")
    confirm_password: str = Field(..., description="Password confirmation")

    @field_validator("new_password")
    @classmethod
    def validate_new_password_length(cls, v: str) -> str:
        validate_password_strength(v)
        return v


class MessageResponse(BaseModel):
    """Generic status and confirmation message response."""

    message: str
