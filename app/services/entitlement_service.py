"""Entitlement service for feature resolution, limit checking, and usage tracking."""

from datetime import datetime, date, timedelta
from typing import Optional
from uuid import UUID
from decimal import Decimal

from supabase import create_client, Client

from app.config import settings
from app.services.models import (
    UserEntitlements,
    UserEntitlement,
    UserUsage,
    UsageDaily,
    UsageMonthly,
    FeatureValueType,
)
from app.exceptions import LimitReachedError, FeatureNotAvailableError, NotFoundError


class EntitlementService:
    """Service for managing user entitlements, features, and usage tracking."""

    def __init__(self):
        """Initialize entitlement service."""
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

    async def get_user_entitlements(self, user_id: UUID) -> UserEntitlements:
        """
        Get all entitlements for a user.

        Resolves features in priority order: Override → Plan Feature → Default

        Args:
            user_id: User ID

        Returns:
            User entitlements with all features resolved
        """
        # Get user's subscription
        subscription_result = (
            self.client.table("subscriptions")
            .select("plan_id, status, subscription_plans(*)")
            .eq("user_id", str(user_id))
            .eq("status", "active")
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )

        if not subscription_result.data:
            # Default to free plan if no subscription
            plan_result = (
                self.client.table("subscription_plans")
                .select("*")
                .eq("code", "free")
                .single()
                .execute()
            )
            plan = plan_result.data
            plan_code = plan["code"]
            plan_name = plan["name"]
            plan_id = plan["id"]
        else:
            subscription = subscription_result.data[0]
            plan = subscription["subscription_plans"]
            plan_code = plan["code"]
            plan_name = plan["name"]
            plan_id = plan["id"]

        # Get all active features
        features_result = (
            self.client.table("features")
            .select("*")
            .eq("is_active", True)
            .execute()
        )

        entitlements = []
        for feature in features_result.data:
            feature_code = feature["code"]
            feature_value = await self.get_feature_value(user_id, feature_code)

            # Determine source
            source = "default"
            if await self._has_override(user_id, feature["id"]):
                source = "override"
            elif plan_id:
                source = "plan"

            entitlement = UserEntitlement(
                feature_code=feature_code,
                feature_name=feature["name"],
                value=feature_value,
                value_type=FeatureValueType(feature["value_type"]),
                source=source,
                unit=feature.get("unit"),
                reset_period=feature.get("reset_period"),
            )
            entitlements.append(entitlement)

        return UserEntitlements(
            user_id=user_id,
            plan_code=plan_code,
            plan_name=plan_name,
            entitlements=entitlements,
        )

    async def get_feature_value(self, user_id: UUID, feature_code: str) -> str:
        """
        Get effective feature value for a user.

        Resolves in priority order: Override → Plan Feature → Default

        Args:
            user_id: User ID
            feature_code: Feature code

        Returns:
            Feature value as string
        """
        # Get feature
        feature_result = (
            self.client.table("features")
            .select("*")
            .eq("code", feature_code)
            .eq("is_active", True)
            .single()
            .execute()
        )

        if not feature_result.data:
            return "false"

        feature = feature_result.data
        feature_id = feature["id"]

        # 1. Check override (highest priority)
        # Check for non-expired overrides
        override_result = (
            self.client.table("user_feature_overrides")
            .select("value, expires_at")
            .eq("user_id", str(user_id))
            .eq("feature_id", feature_id)
            .execute()
        )

        # Filter out expired overrides
        override_value = None
        if override_result.data:
            for override in override_result.data:
                expires_at = override.get("expires_at")
                if not expires_at or datetime.fromisoformat(expires_at.replace("Z", "+00:00")) > datetime.utcnow():
                    override_value = override.get("value")
                    break

        if override_value:
            return override_value

        # 2. Check plan feature
        subscription_result = (
            self.client.table("subscriptions")
            .select("plan_id")
            .eq("user_id", str(user_id))
            .eq("status", "active")
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )

        if subscription_result.data:
            plan_id = subscription_result.data[0]["plan_id"]
            plan_feature_result = (
                self.client.table("plan_features")
                .select("value")
                .eq("plan_id", plan_id)
                .eq("feature_id", feature_id)
                .single()
                .execute()
            )

            if plan_feature_result.data:
                return plan_feature_result.data["value"]

        # 3. Return default value
        return feature.get("default_value", "false")

    async def _has_override(self, user_id: UUID, feature_id: str) -> bool:
        """Check if user has an override for a feature."""
        override_result = (
            self.client.table("user_feature_overrides")
            .select("expires_at")
            .eq("user_id", str(user_id))
            .eq("feature_id", feature_id)
            .limit(1)
            .execute()
        )

        if not override_result.data:
            return False

        # Check if not expired
        override = override_result.data[0]
        expires_at = override.get("expires_at")
        if not expires_at or datetime.fromisoformat(expires_at.replace("Z", "+00:00")) > datetime.utcnow():
            return True

        return False

    async def check_limit(
        self,
        user_id: UUID,
        feature_code: str,
        increment: int = 1,
    ) -> dict:
        """
        Check if user is under the limit for a feature.

        Args:
            user_id: User ID
            feature_code: Feature code
            increment: Amount to check/increment (default 1)

        Returns:
            Dictionary with allowed, current_usage, limit, remaining

        Raises:
            LimitReachedError: If limit is exceeded
        """
        limit_str = await self.get_feature_value(user_id, feature_code)

        if limit_str == "unlimited":
            return {
                "allowed": True,
                "current_usage": 0,
                "limit": "unlimited",
                "remaining": None,
            }

        try:
            limit = int(limit_str)
        except (ValueError, TypeError):
            # If limit is not numeric, treat as unlimited
            return {
                "allowed": True,
                "current_usage": 0,
                "limit": "unlimited",
                "remaining": None,
            }

        # Get current usage
        current_usage = await self._get_current_usage(user_id, feature_code)

        # Check if increment would exceed limit
        if current_usage + increment > limit:
            raise LimitReachedError(
                feature_code=feature_code,
                current_usage=current_usage,
                limit=limit,
                message=f"Limit reached for '{feature_code}': {current_usage}/{limit} used",
            )

        return {
            "allowed": True,
            "current_usage": current_usage,
            "limit": limit_str,
            "remaining": limit - current_usage - increment,
        }

    async def _get_current_usage(self, user_id: UUID, feature_code: str) -> int:
        """Get current usage count for a feature."""
        # Get feature to determine reset period
        feature_result = (
            self.client.table("features")
            .select("reset_period")
            .eq("code", feature_code)
            .single()
            .execute()
        )

        if not feature_result.data:
            return 0

        reset_period = feature_result.data.get("reset_period")

        if reset_period == "daily":
            # Get today's usage
            today = date.today()
            usage_result = (
                self.client.table("usage_tracking")
                .select("usage_count")
                .eq("user_id", str(user_id))
                .eq("feature_code", feature_code)
                .eq("usage_date", today.isoformat())
                .single()
                .execute()
            )

            if usage_result.data:
                return usage_result.data.get("usage_count", 0)
            return 0

        elif reset_period == "monthly":
            # Get current month's usage
            today = date.today()
            month_start = date(today.year, today.month, 1)
            usage_result = (
                self.client.table("usage_tracking")
                .select("usage_count")
                .eq("user_id", str(user_id))
                .eq("feature_code", feature_code)
                .gte("usage_date", month_start.isoformat())
                .execute()
            )

            total = sum(item.get("usage_count", 0) for item in usage_result.data)
            return total

        else:
            # No reset period or "never" - get all-time usage
            usage_result = (
                self.client.table("usage_tracking")
                .select("usage_count")
                .eq("user_id", str(user_id))
                .eq("feature_code", feature_code)
                .execute()
            )

            total = sum(item.get("usage_count", 0) for item in usage_result.data)
            return total

    async def increment_usage(
        self,
        user_id: UUID,
        feature_code: str,
        amount: int = 1,
    ) -> None:
        """
        Increment usage count for a feature.

        Args:
            user_id: User ID
            feature_code: Feature code
            amount: Amount to increment (default 1)
        """
        # Get feature to determine reset period
        feature_result = (
            self.client.table("features")
            .select("reset_period")
            .eq("code", feature_code)
            .single()
            .execute()
        )

        if not feature_result.data:
            return

        reset_period = feature_result.data.get("reset_period")

        if reset_period == "daily":
            # Increment today's usage
            today = date.today()
            usage_result = (
                self.client.table("usage_tracking")
                .select("id, usage_count")
                .eq("user_id", str(user_id))
                .eq("feature_code", feature_code)
                .eq("usage_date", today.isoformat())
                .single()
                .execute()
            )

            if usage_result.data:
                # Update existing record
                current_count = usage_result.data.get("usage_count", 0)
                self.client.table("usage_tracking").update(
                    {"usage_count": current_count + amount}
                ).eq("id", usage_result.data["id"]).execute()
            else:
                # Create new record
                self.client.table("usage_tracking").insert(
                    {
                        "user_id": str(user_id),
                        "feature_code": feature_code,
                        "usage_date": today.isoformat(),
                        "usage_count": amount,
                    }
                ).execute()

        elif reset_period == "monthly":
            # Increment current month's usage
            today = date.today()
            self.client.table("usage_tracking").insert(
                {
                    "user_id": str(user_id),
                    "feature_code": feature_code,
                    "usage_date": today.isoformat(),
                    "usage_count": amount,
                }
            ).execute()

        else:
            # No reset period - just track
            today = date.today()
            self.client.table("usage_tracking").insert(
                {
                    "user_id": str(user_id),
                    "feature_code": feature_code,
                    "usage_date": today.isoformat(),
                    "usage_count": amount,
                }
            ).execute()

    async def get_user_usage(self, user_id: UUID) -> UserUsage:
        """
        Get usage statistics for a user.

        Args:
            user_id: User ID

        Returns:
            User usage statistics
        """
        # Get all active features with reset periods
        features_result = (
            self.client.table("features")
            .select("code, reset_period")
            .eq("is_active", True)
            .not_.is_("reset_period", "null")
            .execute()
        )

        daily_usage = []
        monthly_usage = []

        for feature in features_result.data:
            feature_code = feature["code"]
            reset_period = feature["reset_period"]
            limit_str = await self.get_feature_value(user_id, feature_code)

            if reset_period == "daily":
                # Get last 7 days of usage
                week_ago = date.today() - timedelta(days=7)
                usage_result = (
                    self.client.table("usage_tracking")
                    .select("*")
                    .eq("user_id", str(user_id))
                    .eq("feature_code", feature_code)
                    .gte("usage_date", week_ago.isoformat())
                    .order("usage_date", desc=False)
                    .execute()
                )

                for item in usage_result.data:
                    # Parse date string to datetime
                    usage_date_str = item["usage_date"]
                    if isinstance(usage_date_str, str):
                        usage_date = datetime.fromisoformat(usage_date_str.replace("Z", "+00:00"))
                    else:
                        usage_date = datetime.fromisoformat(str(usage_date_str).replace("Z", "+00:00"))

                    current_usage = item.get("usage_count", 0)
                    remaining = None
                    if limit_str != "unlimited":
                        try:
                            limit = int(limit_str)
                            remaining = max(0, limit - current_usage)
                        except (ValueError, TypeError):
                            pass

                    daily_usage.append(
                        UsageDaily(
                            feature_code=feature_code,
                            usage_date=usage_date,
                            current_usage=current_usage,
                            limit=limit_str,
                            remaining=remaining,
                        )
                    )

            elif reset_period == "monthly":
                # Get last 3 months of usage
                three_months_ago = date.today() - timedelta(days=90)
                usage_result = (
                    self.client.table("usage_tracking")
                    .select("*")
                    .eq("user_id", str(user_id))
                    .eq("feature_code", feature_code)
                    .gte("usage_date", three_months_ago.isoformat())
                    .execute()
                )

                # Group by month
                monthly_data: dict[str, int] = {}
                for item in usage_result.data:
                    usage_date = datetime.fromisoformat(
                        item["usage_date"].replace("Z", "+00:00")
                    )
                    month_key = usage_date.strftime("%Y-%m")
                    monthly_data[month_key] = (
                        monthly_data.get(month_key, 0) + item.get("usage_count", 0)
                    )

                for month_key, current_usage in monthly_data.items():
                    remaining = None
                    if limit_str != "unlimited":
                        try:
                            limit = int(limit_str)
                            remaining = max(0, limit - current_usage)
                        except (ValueError, TypeError):
                            pass

                    monthly_usage.append(
                        UsageMonthly(
                            feature_code=feature_code,
                            usage_month=month_key,
                            current_usage=current_usage,
                            limit=limit_str,
                            remaining=remaining,
                        )
                    )

        return UserUsage(
            user_id=user_id,
            daily=daily_usage,
            monthly=monthly_usage,
        )


# Singleton instance
entitlement_service = EntitlementService()
