"""Users router for user management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from app.services.auth import get_current_user_id
from app.services.user_service import user_service
from app.services.models import (
    UserResponse,
    UserProfile,
    UserSettings,
    UserProfileUpdate,
    UserSettingsUpdate,
    UserEntitlements,
    UserUsage,
    DashboardStats,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
async def get_me(user_id: UUID = Depends(get_current_user_id)):
    """
    Get current user's full data.

    Aggregates profile, settings, subscription, entitlements, usage, and household.

    Args:
        user_id: Current user ID (from token)

    Returns:
        Complete user response
    """
    return await user_service.get_me(user_id)


@router.get("/me/profile", response_model=UserProfile)
async def get_profile(user_id: UUID = Depends(get_current_user_id)):
    """
    Get user profile only.

    Args:
        user_id: Current user ID (from token)

    Returns:
        User profile
    """
    profile = await user_service.get_profile(user_id)
    if not profile:
        raise Exception("Profile not found")
    return profile


@router.patch("/me/profile", response_model=UserProfile)
async def update_profile(
    update: UserProfileUpdate,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Update user profile.

    Args:
        update: Profile update data
        user_id: Current user ID (from token)

    Returns:
        Updated user profile
    """
    return await user_service.update_profile(user_id, update)


@router.get("/me/settings", response_model=UserSettings)
async def get_settings(user_id: UUID = Depends(get_current_user_id)):
    """
    Get user settings only.

    Args:
        user_id: Current user ID (from token)

    Returns:
        User settings
    """
    settings_obj = await user_service.get_settings(user_id)
    if not settings_obj:
        raise Exception("Settings not found")
    return settings_obj


@router.patch("/me/settings", response_model=UserSettings)
async def update_settings(
    update: UserSettingsUpdate,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Update user settings.

    Args:
        update: Settings update data
        user_id: Current user ID (from token)

    Returns:
        Updated user settings
    """
    return await user_service.update_settings(user_id, update)


@router.get("/me/entitlements", response_model=UserEntitlements)
async def get_entitlements(user_id: UUID = Depends(get_current_user_id)):
    """
    Get user entitlements only.

    Args:
        user_id: Current user ID (from token)

    Returns:
        User entitlements
    """
    from app.services.entitlement_service import entitlement_service

    return await entitlement_service.get_user_entitlements(user_id)


@router.get("/me/usage", response_model=UserUsage)
async def get_usage(user_id: UUID = Depends(get_current_user_id)):
    """
    Get user usage statistics only.

    Args:
        user_id: Current user ID (from token)

    Returns:
        User usage statistics
    """
    from app.services.entitlement_service import entitlement_service

    return await entitlement_service.get_user_usage(user_id)


@router.get("/me/stats", response_model=DashboardStats)
async def get_stats(user_id: UUID = Depends(get_current_user_id)):
    """
    Get dashboard statistics.

    Args:
        user_id: Current user ID (from token)

    Returns:
        Dashboard statistics
    """
    return await user_service.get_dashboard_stats(user_id)


@router.delete("/me")
async def delete_account(user_id: UUID = Depends(get_current_user_id)):
    """
    Delete user account.

    Args:
        user_id: Current user ID (from token)

    Returns:
        Success response
    """
    await user_service.delete_user(user_id)
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"message": "Account deleted successfully"},
    )
