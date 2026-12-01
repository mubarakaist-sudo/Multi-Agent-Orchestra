"""API routes for Firebase-backed user identity inspection."""
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.get(
    "/me",
    summary="Retrieve Authenticated User Profile",
)
async def get_current_user_profile(current_user: dict = Depends(get_current_user)):
    """
    Returns the authenticated user's profile derived from the verified
    Firebase ID token.
    """
    return {
        "user": {
            "id": current_user["uid"],
            "email": current_user["email"],
            "is_email_verified": current_user["is_email_verified"],
        }
    }
