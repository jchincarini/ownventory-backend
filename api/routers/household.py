"""Household router for household management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.services.auth import get_current_user_id
from app.services.household_service import household_service
from app.services.models import (
    Household,
    HouseholdMember,
    InviteMemberRequest,
    InviteResponse,
    UpdateRoleRequest,
    AcceptInviteRequest,
    CreateHouseholdRequest,
    UpdateHouseholdRequest,
    HouseholdRole,
)

router = APIRouter(prefix="/household", tags=["household"])


@router.get("", response_model=Household)
async def get_household(user_id: UUID = Depends(get_current_user_id)):
    """
    Get user's household.

    Args:
        user_id: Current user ID (from token)

    Returns:
        Household with members
    """
    household = await household_service.get_household(user_id)
    if not household:
        return JSONResponse(
            status_code=404,
            content={"message": "User has no household"},
        )
    return household


@router.post("", response_model=Household)
async def create_household(
    request: CreateHouseholdRequest,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Create household.

    Args:
        request: Create household request
        user_id: Current user ID (from token)

    Returns:
        Created household
    """
    return await household_service.create_household(user_id, request.name)


@router.patch("", response_model=Household)
async def update_household(
    request: UpdateHouseholdRequest,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Update household name.

    Args:
        request: Update household request
        user_id: Current user ID (from token)

    Returns:
        Updated household
    """
    return await household_service.update_household(user_id, request.name)


@router.get("/members", response_model=list[HouseholdMember])
async def list_members(user_id: UUID = Depends(get_current_user_id)):
    """
    List household members.

    Args:
        user_id: Current user ID (from token)

    Returns:
        List of household members
    """
    return await household_service.list_members(user_id)


@router.post("/members/invite", response_model=InviteResponse)
async def invite_member(
    request: InviteMemberRequest,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Invite member to household.

    Args:
        request: Invite member request
        user_id: Current user ID (from token)

    Returns:
        Invite response
    """
    member = await household_service.invite_member(user_id, request.email, request.role)
    invite_link = f"{settings.app_url}/household/invite/{member.id}"  # Simplified
    return InviteResponse(member=member, invite_link=invite_link)


@router.delete("/members/{id}")
async def remove_member(
    id: UUID,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Remove member from household.

    Args:
        id: Member ID
        user_id: Current user ID (from token)

    Returns:
        Success response
    """
    await household_service.remove_member(user_id, id)
    return JSONResponse(content={"message": "Member removed successfully"})


@router.patch("/members/{id}/role", response_model=HouseholdMember)
async def update_member_role(
    id: UUID,
    request: UpdateRoleRequest,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Update member role.

    Args:
        id: Member ID
        request: Update role request
        user_id: Current user ID (from token)

    Returns:
        Updated member
    """
    return await household_service.update_member_role(user_id, id, request.role)


@router.post("/members/accept", response_model=HouseholdMember)
async def accept_invite(
    request: AcceptInviteRequest,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Accept household invitation.

    Args:
        request: Accept invite request
        user_id: Current user ID (from token)

    Returns:
        Updated member
    """
    return await household_service.accept_invite(user_id, request.invite_token)


@router.post("/members/decline")
async def decline_invite(request: AcceptInviteRequest):
    """
    Decline household invitation.

    Args:
        request: Accept invite request (contains invite_token)

    Returns:
        Success response
    """
    await household_service.decline_invite(request.invite_token)
    return JSONResponse(content={"message": "Invitation declined"})


@router.post("/leave")
async def leave_household(user_id: UUID = Depends(get_current_user_id)):
    """
    Leave household.

    Args:
        user_id: Current user ID (from token)

    Returns:
        Success response
    """
    await household_service.leave_household(user_id)
    return JSONResponse(content={"message": "Left household successfully"})
