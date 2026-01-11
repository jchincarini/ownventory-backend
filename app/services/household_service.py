"""Household service for household and member management."""

import uuid
from datetime import datetime
from typing import Optional
from uuid import UUID

from supabase import create_client, Client

from app.config import settings
from app.services.models import (
    Household,
    HouseholdMember,
    HouseholdRole,
    MemberStatus,
)
from app.services.entitlement_service import entitlement_service
from app.exceptions import NotFoundError, LimitReachedError, ForbiddenError


class HouseholdService:
    """Service for household management and member operations."""

    def __init__(self):
        """Initialize household service."""
        self._client: Client | None = None

    @property
    def client(self) -> Client:
        """Get Supabase client (lazy initialization)."""
        if self._client is None:
            self._client = create_client(
                settings.supabase_url,
                settings.supabase_service_role_key,
            )
        return self._client

    async def get_household(self, user_id: UUID) -> Optional[Household]:
        """
        Get user's household with members.

        Args:
            user_id: User ID

        Returns:
            Household with members or None if user has no household
        """
        # Check if user is a member of a household
        member_result = (
            self.client.table("household_members")
            .select("household_id")
            .eq("user_id", str(user_id))
            .eq("status", "active")
            .single()
            .execute()
        )

        if not member_result.data:
            return None

        household_id = member_result.data["household_id"]

        # Get household
        household_result = (
            self.client.table("households")
            .select("*")
            .eq("id", household_id)
            .single()
            .execute()
        )

        if not household_result.data:
            return None

        household_data = household_result.data

        # Get members
        members_result = (
            self.client.table("household_members")
            .select("*, user_profiles(*)")
            .eq("household_id", household_id)
            .execute()
        )

        members = []
        for member_data in (members_result.data if members_result.data else []):
            user_profile = member_data.get("user_profiles")
            members.append(
                HouseholdMember(
                    id=UUID(member_data["id"]),
                    user_id=UUID(member_data["user_id"]) if member_data.get("user_id") else None,
                    household_id=UUID(member_data["household_id"]),
                    email=member_data["email"],
                    name=member_data.get("name") or (user_profile.get("name") if user_profile else None),
                    avatar_url=member_data.get("avatar_url") or (user_profile.get("avatar_url") if user_profile else None),
                    role=HouseholdRole(member_data["role"]),
                    status=MemberStatus(member_data["status"]),
                    invited_by=UUID(member_data["invited_by"]),
                    joined_at=(
                        datetime.fromisoformat(member_data["joined_at"].replace("Z", "+00:00"))
                        if member_data.get("joined_at")
                        else None
                    ),
                    created_at=datetime.fromisoformat(member_data["created_at"].replace("Z", "+00:00")),
                )
            )

        return Household(
            id=UUID(household_data["id"]),
            name=household_data["name"],
            owner_id=UUID(household_data["owner_id"]),
            created_at=datetime.fromisoformat(household_data["created_at"].replace("Z", "+00:00")),
            updated_at=datetime.fromisoformat(household_data["updated_at"].replace("Z", "+00:00")),
            members=members,
        )

    async def create_household(self, user_id: UUID, name: str) -> Household:
        """
        Create household and set user as owner.

        Args:
            user_id: User ID
            name: Household name

        Returns:
            Created household
        """
        # Create household
        household_result = (
            self.client.table("households")
            .insert(
                {
                    "name": name,
                    "owner_id": str(user_id),
                }
            )
            .execute()
        )

        if not household_result.data:
            raise Exception("Failed to create household")

        household_data = household_result.data[0]
        household_id = household_data["id"]

        # Add user as owner member
        self.client.table("household_members").insert(
            {
                "household_id": household_id,
                "user_id": str(user_id),
                "email": "",  # Will be filled from user profile
                "role": "owner",
                "status": "active",
                "invited_by": str(user_id),
                "joined_at": datetime.utcnow().isoformat(),
            }
        ).execute()

        return await self.get_household(user_id)

    async def update_household(self, user_id: UUID, name: str) -> Household:
        """
        Update household name (owner/admin only).

        Args:
            user_id: User ID
            name: New household name

        Returns:
            Updated household
        """
        household = await self.get_household(user_id)
        if not household:
            raise NotFoundError("Household", "user has no household")

        # Check permissions
        member = next((m for m in household.members if m.user_id == user_id), None)
        if not member or member.role not in (HouseholdRole.owner, HouseholdRole.admin):
            raise ForbiddenError("Only owner or admin can update household")

        # Update household
        self.client.table("households").update({"name": name}).eq("id", str(household.id)).execute()

        return await self.get_household(user_id)

    async def list_members(self, user_id: UUID) -> list[HouseholdMember]:
        """
        List household members.

        Args:
            user_id: User ID

        Returns:
            List of household members
        """
        household = await self.get_household(user_id)
        if not household:
            raise NotFoundError("Household", "user has no household")

        return household.members

    async def invite_member(
        self,
        user_id: UUID,
        email: str,
        role: HouseholdRole = HouseholdRole.member,
    ) -> HouseholdMember:
        """
        Invite member to household.

        Args:
            user_id: User ID (inviter)
            email: Member email
            role: Member role

        Returns:
            Created member invitation
        """
        household = await self.get_household(user_id)
        if not household:
            raise NotFoundError("Household", "user has no household")

        # Check permissions (owner/admin only)
        member = next((m for m in household.members if m.user_id == user_id), None)
        if not member or member.role not in (HouseholdRole.owner, HouseholdRole.admin):
            raise ForbiddenError("Only owner or admin can invite members")

        # Check household member limit
        current_count = len([m for m in household.members if m.status == MemberStatus.active])
        await entitlement_service.check_limit(user_id, "household_members", increment=1)

        # Check if email already exists in household
        existing = next((m for m in household.members if m.email == email), None)
        if existing:
            raise ForbiddenError("Email already invited or is a member")

        # Generate invite token
        invite_token = str(uuid.uuid4())

        # Create member invitation
        member_result = (
            self.client.table("household_members")
            .insert(
                {
                    "household_id": str(household.id),
                    "email": email,
                    "role": role.value,
                    "status": "pending",
                    "invited_by": str(user_id),
                    "invite_token": invite_token,
                }
            )
            .execute()
        )

        if not member_result.data:
            raise Exception("Failed to invite member")

        member_data = member_result.data[0]

        # Check if user with email exists
        user_result = (
            self.client.table("user_profiles")
            .select("id, name")
            .eq("email", email)
            .single()
            .execute()
        )

        user_name = None
        user_uuid = None
        if user_result.data:
            user_uuid = UUID(user_result.data["id"])
            user_name = user_result.data.get("name")

        return HouseholdMember(
            id=UUID(member_data["id"]),
            user_id=user_uuid,
            household_id=UUID(member_data["household_id"]),
            email=member_data["email"],
            name=user_name,
            avatar_url=None,
            role=HouseholdRole(member_data["role"]),
            status=MemberStatus(member_data["status"]),
            invited_by=UUID(member_data["invited_by"]),
            joined_at=None,
            created_at=datetime.fromisoformat(member_data["created_at"].replace("Z", "+00:00")),
        )

    async def accept_invite(self, user_id: UUID, invite_token: str) -> HouseholdMember:
        """
        Accept household invitation.

        Args:
            user_id: User ID
            invite_token: Invitation token

        Returns:
            Updated household member
        """
        # Find invitation
        member_result = (
            self.client.table("household_members")
            .select("*")
            .eq("invite_token", invite_token)
            .eq("status", "pending")
            .single()
            .execute()
        )

        if not member_result.data:
            raise NotFoundError("Invitation", invite_token)

        member_data = member_result.data

        # Get user email
        user_result = (
            self.client.table("user_profiles")
            .select("email")
            .eq("id", str(user_id))
            .single()
            .execute()
        )

        if not user_result.data:
            raise NotFoundError("User profile", str(user_id))

        user_email = user_result.data["email"]

        # Verify email matches
        if member_data["email"] != user_email:
            raise ForbiddenError("Email does not match invitation")

        # Update member
        self.client.table("household_members").update(
            {
                "user_id": str(user_id),
                "status": "active",
                "joined_at": datetime.utcnow().isoformat(),
                "invite_token": None,
            }
        ).eq("id", member_data["id"]).execute()

        # Get updated member
        updated_result = (
            self.client.table("household_members")
            .select("*")
            .eq("id", member_data["id"])
            .single()
            .execute()
        )

        updated_data = updated_result.data[0]

        return HouseholdMember(
            id=UUID(updated_data["id"]),
            user_id=UUID(updated_data["user_id"]),
            household_id=UUID(updated_data["household_id"]),
            email=updated_data["email"],
            name=None,
            avatar_url=None,
            role=HouseholdRole(updated_data["role"]),
            status=MemberStatus(updated_data["status"]),
            invited_by=UUID(updated_data["invited_by"]),
            joined_at=datetime.fromisoformat(updated_data["joined_at"].replace("Z", "+00:00")),
            created_at=datetime.fromisoformat(updated_data["created_at"].replace("Z", "+00:00")),
        )

    async def decline_invite(self, invite_token: str) -> None:
        """
        Decline household invitation.

        Args:
            invite_token: Invitation token
        """
        # Delete invitation
        self.client.table("household_members").delete().eq("invite_token", invite_token).execute()

    async def update_member_role(
        self,
        user_id: UUID,
        member_id: UUID,
        role: HouseholdRole,
    ) -> HouseholdMember:
        """
        Update member role (owner only).

        Args:
            user_id: User ID (requester)
            member_id: Member ID
            role: New role

        Returns:
            Updated member
        """
        household = await self.get_household(user_id)
        if not household:
            raise NotFoundError("Household", "user has no household")

        # Check permissions (owner only)
        member = next((m for m in household.members if m.user_id == user_id), None)
        if not member or member.role != HouseholdRole.owner:
            raise ForbiddenError("Only owner can update member roles")

        # Update member role
        self.client.table("household_members").update({"role": role.value}).eq("id", str(member_id)).execute()

        # Get updated member
        updated_result = (
            self.client.table("household_members")
            .select("*")
            .eq("id", str(member_id))
            .single()
            .execute()
        )

        updated_data = updated_result.data[0]

        return HouseholdMember(
            id=UUID(updated_data["id"]),
            user_id=UUID(updated_data["user_id"]) if updated_data.get("user_id") else None,
            household_id=UUID(updated_data["household_id"]),
            email=updated_data["email"],
            name=updated_data.get("name"),
            avatar_url=updated_data.get("avatar_url"),
            role=HouseholdRole(updated_data["role"]),
            status=MemberStatus(updated_data["status"]),
            invited_by=UUID(updated_data["invited_by"]),
            joined_at=(
                datetime.fromisoformat(updated_data["joined_at"].replace("Z", "+00:00"))
                if updated_data.get("joined_at")
                else None
            ),
            created_at=datetime.fromisoformat(updated_data["created_at"].replace("Z", "+00:00")),
        )

    async def remove_member(self, user_id: UUID, member_id: UUID) -> None:
        """
        Remove member from household (owner/admin only).

        Args:
            user_id: User ID (requester)
            member_id: Member ID to remove
        """
        household = await self.get_household(user_id)
        if not household:
            raise NotFoundError("Household", "user has no household")

        # Check permissions (owner/admin only)
        member = next((m for m in household.members if m.user_id == user_id), None)
        if not member or member.role not in (HouseholdRole.owner, HouseholdRole.admin):
            raise ForbiddenError("Only owner or admin can remove members")

        # Get member to remove
        member_to_remove = next((m for m in household.members if m.id == member_id), None)
        if not member_to_remove:
            raise NotFoundError("Household member", str(member_id))

        # Cannot remove owner
        if member_to_remove.role == HouseholdRole.owner:
            raise ForbiddenError("Cannot remove household owner")

        # Delete member
        self.client.table("household_members").delete().eq("id", str(member_id)).execute()

    async def leave_household(self, user_id: UUID) -> None:
        """
        Leave household.

        Args:
            user_id: User ID
        """
        household = await self.get_household(user_id)
        if not household:
            raise NotFoundError("Household", "user has no household")

        # Cannot leave if owner
        member = next((m for m in household.members if m.user_id == user_id), None)
        if member and member.role == HouseholdRole.owner:
            raise ForbiddenError("Owner cannot leave household. Transfer ownership first or delete household.")

        # Remove member
        self.client.table("household_members").delete().eq("user_id", str(user_id)).execute()


# Singleton instance
household_service = HouseholdService()
