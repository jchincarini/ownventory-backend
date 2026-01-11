"""User service for profile, settings, and user data management."""

from datetime import datetime, date, timedelta
from typing import Optional
from uuid import UUID
from decimal import Decimal

from supabase import create_client, Client

from app.config import settings
from app.services.models import (
    UserProfile,
    UserSettings,
    UserResponse,
    UserProfileUpdate,
    UserSettingsUpdate,
    SubscriptionWithPlan,
    SubscriptionPlan,
    SubscriptionPrice,
    SubscriptionStatus,
    BillingInterval,
    DashboardStats,
    HouseholdInfo,
    HouseholdRole,
    Category,
)
from app.services.entitlement_service import entitlement_service
from app.exceptions import NotFoundError, ConflictError


class UserService:
    """Service for user profile, settings, and data management."""

    def __init__(self):
        """Initialize user service."""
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

    async def get_me(self, user_id: UUID) -> UserResponse:
        """
        Get full user data for /me endpoint.

        Aggregates profile, settings, subscription, entitlements, usage, and household.

        Args:
            user_id: User ID

        Returns:
            Complete user response
        """
        # 1. Get profile
        profile = await self.get_profile(user_id)
        if not profile:
            raise NotFoundError("User profile", str(user_id))

        # 2. Get settings
        settings_obj = await self.get_settings(user_id)
        if not settings_obj:
            raise NotFoundError("User settings", str(user_id))

        # 3. Get subscription
        subscription = await self._get_subscription_with_plan(user_id)
        if not subscription:
            raise NotFoundError("Subscription", str(user_id))

        # 4. Get entitlements
        entitlements = await entitlement_service.get_user_entitlements(user_id)

        # 5. Get usage
        usage = await entitlement_service.get_user_usage(user_id)

        # 6. Get household info (optional)
        household = await self._get_household_info(user_id)

        # 7. Update last_seen
        await self.update_last_seen(user_id)

        return UserResponse(
            profile=profile,
            settings=settings_obj,
            subscription=subscription,
            entitlements=entitlements,
            usage=usage,
            household=household,
        )

    async def get_profile(self, user_id: UUID) -> Optional[UserProfile]:
        """
        Get user profile by ID.

        Args:
            user_id: User ID

        Returns:
            User profile or None if not found
        """
        result = (
            self.client.table("user_profiles")
            .select("*")
            .eq("id", str(user_id))
            .single()
            .execute()
        )

        if not result.data:
            return None

        data = result.data
        return UserProfile(
            id=UUID(data["id"]),
            email=data["email"],
            name=data["name"],
            avatar_url=data.get("avatar_url"),
            provider=data.get("provider", "email"),
            is_verified=data.get("is_verified", False),
            created_at=datetime.fromisoformat(data["created_at"].replace("Z", "+00:00")),
            updated_at=datetime.fromisoformat(data["updated_at"].replace("Z", "+00:00")),
            last_seen_at=(
                datetime.fromisoformat(data["last_seen_at"].replace("Z", "+00:00"))
                if data.get("last_seen_at")
                else None
            ),
        )

    async def update_profile(self, user_id: UUID, update: UserProfileUpdate) -> UserProfile:
        """
        Update user profile.

        Args:
            user_id: User ID
            update: Profile update data

        Returns:
            Updated user profile
        """
        update_data = {}
        if update.name is not None:
            update_data["name"] = update.name
        if update.avatar_url is not None:
            update_data["avatar_url"] = update.avatar_url

        if update_data:
            self.client.table("user_profiles").update(update_data).eq("id", str(user_id)).execute()

        profile = await self.get_profile(user_id)
        if not profile:
            raise NotFoundError("User profile", str(user_id))
        return profile

    async def get_settings(self, user_id: UUID) -> Optional[UserSettings]:
        """
        Get user settings by ID.

        Args:
            user_id: User ID

        Returns:
            User settings or None if not found
        """
        result = (
            self.client.table("user_settings")
            .select("*")
            .eq("user_id", str(user_id))
            .single()
            .execute()
        )

        if not result.data:
            return None

        data = result.data
        return UserSettings(
            user_id=UUID(data["user_id"]),
            push_notifications=data.get("push_notifications", True),
            email_notifications=data.get("email_notifications", True),
            dark_mode=data.get("dark_mode", True),
            biometric_enabled=data.get("biometric_enabled", False),
            language=data.get("language", "en"),
            timezone=data.get("timezone", "UTC"),
            updated_at=datetime.fromisoformat(data["updated_at"].replace("Z", "+00:00")),
        )

    async def update_settings(self, user_id: UUID, update: UserSettingsUpdate) -> UserSettings:
        """
        Update user settings.

        Args:
            user_id: User ID
            update: Settings update data

        Returns:
            Updated user settings
        """
        update_data = {}
        if update.push_notifications is not None:
            update_data["push_notifications"] = update.push_notifications
        if update.email_notifications is not None:
            update_data["email_notifications"] = update.email_notifications
        if update.dark_mode is not None:
            update_data["dark_mode"] = update.dark_mode
        if update.biometric_enabled is not None:
            update_data["biometric_enabled"] = update.biometric_enabled
        if update.language is not None:
            update_data["language"] = update.language
        if update.timezone is not None:
            update_data["timezone"] = update.timezone

        if update_data:
            self.client.table("user_settings").update(update_data).eq("user_id", str(user_id)).execute()

        settings_obj = await self.get_settings(user_id)
        if not settings_obj:
            raise NotFoundError("User settings", str(user_id))
        return settings_obj

    async def update_last_seen(self, user_id: UUID) -> None:
        """
        Update user's last seen timestamp.

        Args:
            user_id: User ID
        """
        self.client.table("user_profiles").update(
            {"last_seen_at": datetime.utcnow().isoformat()}
        ).eq("id", str(user_id)).execute()

    async def _get_subscription_with_plan(self, user_id: UUID) -> Optional[SubscriptionWithPlan]:
        """Get subscription with plan and price details."""
        result = (
            self.client.table("subscriptions")
            .select("*, subscription_plans(*)")
            .eq("user_id", str(user_id))
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )

        if not result.data:
            # Create default free subscription if none exists
            return await self._create_default_subscription(user_id)

        sub_data = result.data[0]
        plan_data = sub_data["subscription_plans"]

        # Get price separately if price_id exists
        price_data = None
        if sub_data.get("price_id"):
            price_result = (
                self.client.table("subscription_prices")
                .select("*")
                .eq("id", sub_data["price_id"])
                .single()
                .execute()
            )
            if price_result.data:
                price_data = price_result.data

        plan = SubscriptionPlan(
            id=UUID(plan_data["id"]),
            code=plan_data["code"],
            name=plan_data["name"],
            tagline=plan_data.get("tagline"),
            description=plan_data.get("description"),
            is_active=plan_data.get("is_active", True),
            sort_order=plan_data.get("sort_order", 0),
        )

        price = None
        if price_data:
            price = SubscriptionPrice(
                id=UUID(price_data["id"]),
                plan_id=UUID(price_data["plan_id"]),
                unit_amount=price_data["unit_amount"],
                currency=price_data.get("currency", "usd"),
                interval=BillingInterval(price_data["interval"]),
                stripe_price_id=price_data.get("stripe_price_id"),
            )

        return SubscriptionWithPlan(
            id=UUID(sub_data["id"]),
            user_id=UUID(sub_data["user_id"]),
            plan=plan,
            price=price,
            status=SubscriptionStatus(sub_data["status"]),
            current_period_start=(
                datetime.fromisoformat(sub_data["current_period_start"].replace("Z", "+00:00"))
                if sub_data.get("current_period_start")
                else None
            ),
            current_period_end=(
                datetime.fromisoformat(sub_data["current_period_end"].replace("Z", "+00:00"))
                if sub_data.get("current_period_end")
                else None
            ),
            cancel_at_period_end=sub_data.get("cancel_at_period_end", False),
            stripe_subscription_id=sub_data.get("stripe_subscription_id"),
        )

    async def _create_default_subscription(self, user_id: UUID) -> SubscriptionWithPlan:
        """Create default free subscription for user."""
        # Get free plan
        plan_result = (
            self.client.table("subscription_plans")
            .select("*")
            .eq("code", "free")
            .single()
            .execute()
        )

        if not plan_result.data:
            raise NotFoundError("Free subscription plan", "free")

        plan_data = plan_result.data
        plan_id = plan_data["id"]

        # Create subscription
        subscription_result = (
            self.client.table("subscriptions")
            .insert(
                {
                    "user_id": str(user_id),
                    "plan_id": plan_id,
                    "status": "active",
                }
            )
            .execute()
        )

        if not subscription_result.data:
            raise Exception("Failed to create default subscription")

        # Return subscription with plan
        return await self._get_subscription_with_plan(user_id)

    async def _get_household_info(self, user_id: UUID) -> Optional[HouseholdInfo]:
        """Get household info for user."""
        # Check if user is a member of a household
        member_result = (
            self.client.table("household_members")
            .select("household_id, role, households(*)")
            .eq("user_id", str(user_id))
            .eq("status", "active")
            .single()
            .execute()
        )

        if not member_result.data:
            return None

        member_data = member_result.data
        household_id = member_data["household_id"]

        # Get member count
        count_result = (
            self.client.table("household_members")
            .select("id", count="exact")
            .eq("household_id", household_id)
            .eq("status", "active")
            .execute()
        )

        member_count = count_result.count if count_result.count else 1

        return HouseholdInfo(
            id=UUID(household_id),
            name=member_data.get("households", {}).get("name", ""),
            role=HouseholdRole(member_data["role"]),
            member_count=member_count,
        )

    async def get_dashboard_stats(self, user_id: UUID) -> DashboardStats:
        """
        Get dashboard statistics for user.

        Args:
            user_id: User ID

        Returns:
            Dashboard statistics
        """
        # Get all items for user
        items_result = (
            self.client.table("inventory_items")
            .select("*")
            .eq("user_id", str(user_id))
            .execute()
        )

        items = items_result.data if items_result.data else []

        # Calculate totals
        total_items = len(items)
        total_value = Decimal("0")
        currency = "USD"
        active_warranties = 0
        expiring_soon = 0
        items_by_category: dict[str, int] = {}

        today = date.today()
        thirty_days_from_now = today + timedelta(days=30)

        for item in items:
            # Total value
            value = Decimal(str(item.get("purchase_value", 0)))
            total_value += value
            currency = item.get("currency", "USD")

            # Category count
            category = item.get("category", "Other")
            items_by_category[category] = items_by_category.get(category, 0) + 1

            # Warranty status
            if item.get("has_warranty") and item.get("warranty_expiration"):
                expiry_date = datetime.fromisoformat(
                    item["warranty_expiration"].replace("Z", "+00:00")
                ).date()
                if expiry_date > today:
                    active_warranties += 1
                if today <= expiry_date <= thirty_days_from_now:
                    expiring_soon += 1

        return DashboardStats(
            total_items=total_items,
            total_value=total_value,
            currency=currency,
            active_warranties=active_warranties,
            expiring_soon=expiring_soon,
            items_by_category=items_by_category,
        )

    async def delete_user(self, user_id: UUID) -> None:
        """
        Delete user account.

        Note: This is a soft delete - actual deletion should be handled by Supabase Auth.

        Args:
            user_id: User ID
        """
        # In a production system, you might want to:
        # 1. Soft delete by marking as deleted
        # 2. Delete related data (items, household memberships, etc.)
        # 3. Cancel subscriptions
        # 4. Delete from Supabase Auth

        # For now, this is a placeholder
        # The actual deletion should be handled by Supabase Auth cascade delete
        pass


# Singleton instance
user_service = UserService()
