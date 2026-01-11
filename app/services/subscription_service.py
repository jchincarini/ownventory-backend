"""Subscription service with Stripe integration."""

from datetime import datetime
from typing import Optional
from uuid import UUID

import stripe
from supabase import create_client, Client

from app.config import settings
from app.services.models import (
    SubscriptionPlan,
    SubscriptionPrice,
    PlanWithPrices,
    PlanFeature,
    BillingInterval,
)
from app.exceptions import NotFoundError

# Initialize Stripe
stripe.api_key = settings.stripe_secret_key


class SubscriptionService:
    """Service for subscription and plan management with Stripe integration."""

    def __init__(self):
        """Initialize subscription service."""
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

    async def get_plans(self) -> list[PlanWithPrices]:
        """
        Get all available subscription plans with prices and features.

        Returns:
            List of plans with prices and features
        """
        # Get all active plans
        plans_result = (
            self.client.table("subscription_plans")
            .select("*")
            .eq("is_active", True)
            .order("sort_order", desc=False)
            .execute()
        )

        plans_with_prices = []

        for plan_data in plans_result.data:
            plan_id = plan_data["id"]

            # Get prices for this plan
            prices_result = (
                self.client.table("subscription_prices")
                .select("*")
                .eq("plan_id", plan_id)
                .eq("is_active", True)
                .execute()
            )

            prices = []
            for price_data in prices_result.data:
                prices.append(
                    SubscriptionPrice(
                        id=UUID(price_data["id"]),
                        plan_id=UUID(price_data["plan_id"]),
                        unit_amount=price_data["unit_amount"],
                        currency=price_data.get("currency", "usd"),
                        interval=BillingInterval(price_data["interval"]),
                        stripe_price_id=price_data.get("stripe_price_id"),
                    )
                )

            # Get features for this plan
            plan_features_result = (
                self.client.table("plan_features")
                .select("value, features(*)")
                .eq("plan_id", plan_id)
                .execute()
            )

            features = []
            for pf_data in plan_features_result.data:
                feature_data = pf_data["features"]
                features.append(
                    PlanFeature(
                        code=feature_data["code"],
                        name=feature_data["name"],
                        value=pf_data["value"],
                        included=pf_data["value"] not in ("false", "0", ""),
                    )
                )

            plan = SubscriptionPlan(
                id=UUID(plan_data["id"]),
                code=plan_data["code"],
                name=plan_data["name"],
                tagline=plan_data.get("tagline"),
                description=plan_data.get("description"),
                is_active=plan_data.get("is_active", True),
                sort_order=plan_data.get("sort_order", 0),
            )

            plans_with_prices.append(
                PlanWithPrices(
                    plan=plan,
                    prices=prices,
                    features=features,
                )
            )

        return plans_with_prices

    async def get_current_subscription(self, user_id: UUID):
        """Get current subscription for user (delegated to user_service)."""
        # This is handled by user_service._get_subscription_with_plan
        # Import here to avoid circular dependency
        from app.services.user_service import user_service

        return await user_service._get_subscription_with_plan(user_id)

    async def create_checkout_session(
        self,
        user_id: UUID,
        price_id: UUID,
        success_url: str,
        cancel_url: str,
    ) -> dict:
        """
        Create Stripe checkout session.

        Args:
            user_id: User ID
            price_id: Subscription price ID (database UUID)
            success_url: Success redirect URL
            cancel_url: Cancel redirect URL

        Returns:
            Checkout session response with checkout_url and session_id
        """
        # Get price details
        price_result = (
            self.client.table("subscription_prices")
            .select("*")
            .eq("id", str(price_id))
            .single()
            .execute()
        )

        if not price_result.data:
            raise NotFoundError("Subscription price", str(price_id))

        price_data = price_result.data
        stripe_price_id = price_data.get("stripe_price_id")

        if not stripe_price_id:
            raise NotFoundError("Stripe price ID", "not configured")

        # Get or create Stripe customer
        user_result = (
            self.client.table("user_profiles")
            .select("email, name")
            .eq("id", str(user_id))
            .single()
            .execute()
        )

        if not user_result.data:
            raise NotFoundError("User profile", str(user_id))

        user_data = user_result.data
        customer_email = user_data["email"]

        # Get existing subscription to find customer ID
        subscription_result = (
            self.client.table("subscriptions")
            .select("stripe_customer_id")
            .eq("user_id", str(user_id))
            .limit(1)
            .execute()
        )

        stripe_customer_id = None
        if subscription_result.data and subscription_result.data[0].get("stripe_customer_id"):
            stripe_customer_id = subscription_result.data[0]["stripe_customer_id"]
        else:
            # Create Stripe customer
            customer = stripe.Customer.create(
                email=customer_email,
                name=user_data.get("name"),
                metadata={"user_id": str(user_id)},
            )
            stripe_customer_id = customer.id

            # Store customer ID in subscription if exists
            if subscription_result.data:
                self.client.table("subscriptions").update(
                    {"stripe_customer_id": stripe_customer_id}
                ).eq("user_id", str(user_id)).execute()

        # Create checkout session
        session = stripe.checkout.Session.create(
            customer=stripe_customer_id,
            payment_method_types=["card"],
            line_items=[
                {
                    "price": stripe_price_id,
                    "quantity": 1,
                }
            ],
            mode="subscription",
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={"user_id": str(user_id), "price_id": str(price_id)},
        )

        return {
            "checkout_url": session.url,
            "session_id": session.id,
        }

    async def create_portal_session(self, user_id: UUID, return_url: str) -> dict:
        """
        Create Stripe customer portal session.

        Args:
            user_id: User ID
            return_url: Return URL after portal

        Returns:
            Portal session response with portal_url
        """
        # Get Stripe customer ID
        subscription_result = (
            self.client.table("subscriptions")
            .select("stripe_customer_id")
            .eq("user_id", str(user_id))
            .limit(1)
            .execute()
        )

        if not subscription_result.data or not subscription_result.data[0].get("stripe_customer_id"):
            raise NotFoundError("Stripe customer", "not found")

        stripe_customer_id = subscription_result.data[0]["stripe_customer_id"]

        # Create portal session
        session = stripe.billing_portal.Session.create(
            customer=stripe_customer_id,
            return_url=return_url,
        )

        return {
            "portal_url": session.url,
        }

    async def cancel_subscription(self, user_id: UUID) -> None:
        """
        Cancel user subscription (mark for cancellation at period end).

        Args:
            user_id: User ID
        """
        subscription_result = (
            self.client.table("subscriptions")
            .select("stripe_subscription_id")
            .eq("user_id", str(user_id))
            .eq("status", "active")
            .limit(1)
            .execute()
        )

        if not subscription_result.data:
            raise NotFoundError("Active subscription", str(user_id))

        stripe_subscription_id = subscription_result.data[0].get("stripe_subscription_id")

        if stripe_subscription_id:
            # Cancel in Stripe (cancels at period end)
            stripe.Subscription.modify(
                stripe_subscription_id,
                cancel_at_period_end=True,
            )

        # Update database
        self.client.table("subscriptions").update(
            {"cancel_at_period_end": True}
        ).eq("user_id", str(user_id)).execute()

    async def handle_webhook(self, payload: bytes, sig_header: str) -> dict:
        """
        Handle Stripe webhook events.

        Args:
            payload: Webhook payload
            sig_header: Stripe signature header

        Returns:
            Processing result
        """
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.stripe_webhook_secret
            )
        except ValueError:
            raise Exception("Invalid payload")
        except stripe.error.SignatureVerificationError:
            raise Exception("Invalid signature")

        event_type = event["type"]
        event_data = event["data"]["object"]

        # Handle different event types
        if event_type == "checkout.session.completed":
            await self._handle_checkout_completed(event_data)
        elif event_type == "customer.subscription.updated":
            await self._handle_subscription_updated(event_data)
        elif event_type == "customer.subscription.deleted":
            await self._handle_subscription_deleted(event_data)
        elif event_type == "invoice.payment_succeeded":
            await self._handle_payment_succeeded(event_data)
        elif event_type == "invoice.payment_failed":
            await self._handle_payment_failed(event_data)

        return {"status": "processed"}

    async def _handle_checkout_completed(self, session_data: dict) -> None:
        """Handle checkout.session.completed event."""
        metadata = session_data.get("metadata", {})
        user_id = metadata.get("user_id")
        price_id = metadata.get("price_id")

        if not user_id or not price_id:
            return

        subscription_id = session_data.get("subscription")

        # Get price details
        price_result = (
            self.client.table("subscription_prices")
            .select("plan_id")
            .eq("id", price_id)
            .single()
            .execute()
        )

        if not price_result.data:
            return

        plan_id = price_result.data["plan_id"]

        # Update or create subscription
        # Check if subscription exists
        existing = (
            self.client.table("subscriptions")
            .select("id")
            .eq("user_id", user_id)
            .execute()
        )

        if existing.data:
            # Update existing subscription
            self.client.table("subscriptions").update(
                {
                    "plan_id": plan_id,
                    "price_id": price_id,
                    "status": "active",
                    "stripe_subscription_id": subscription_id,
                    "stripe_customer_id": session_data.get("customer"),
                }
            ).eq("user_id", user_id).execute()
        else:
            # Create new subscription
            self.client.table("subscriptions").insert(
                {
                    "user_id": user_id,
                    "plan_id": plan_id,
                    "price_id": price_id,
                    "status": "active",
                    "stripe_subscription_id": subscription_id,
                    "stripe_customer_id": session_data.get("customer"),
                }
            ).execute()

    async def _handle_subscription_updated(self, subscription_data: dict) -> None:
        """Handle customer.subscription.updated event."""
        subscription_id = subscription_data["id"]
        customer_id = subscription_data["customer"]
        status_str = subscription_data["status"]
        current_period_start = datetime.fromtimestamp(
            subscription_data["current_period_start"]
        ).isoformat()
        current_period_end = datetime.fromtimestamp(
            subscription_data["current_period_end"]
        ).isoformat()
        cancel_at_period_end = subscription_data.get("cancel_at_period_end", False)

        # Update subscription
        self.client.table("subscriptions").update(
            {
                "status": status_str,
                "current_period_start": current_period_start,
                "current_period_end": current_period_end,
                "cancel_at_period_end": cancel_at_period_end,
            }
        ).eq("stripe_subscription_id", subscription_id).execute()

    async def _handle_subscription_deleted(self, subscription_data: dict) -> None:
        """Handle customer.subscription.deleted event."""
        subscription_id = subscription_data["id"]

        # Get subscription to find plan_id
        subscription_result = (
            self.client.table("subscriptions")
            .select("plan_id")
            .eq("stripe_subscription_id", subscription_id)
            .single()
            .execute()
        )

        if not subscription_result.data:
            return

        # Get free plan
        free_plan_result = (
            self.client.table("subscription_plans")
            .select("id")
            .eq("code", "free")
            .single()
            .execute()
        )

        if not free_plan_result.data:
            return

        free_plan_id = free_plan_result.data["id"]

        # Update to free plan
        self.client.table("subscriptions").update(
            {
                "plan_id": free_plan_id,
                "status": "active",
                "price_id": None,
            }
        ).eq("stripe_subscription_id", subscription_id).execute()

    async def _handle_payment_succeeded(self, invoice_data: dict) -> None:
        """Handle invoice.payment_succeeded event."""
        # Subscription should already be updated by subscription.updated event
        pass

    async def _handle_payment_failed(self, invoice_data: dict) -> None:
        """Handle invoice.payment_failed event."""
        subscription_id = invoice_data.get("subscription")
        if subscription_id:
            # Update subscription status to past_due
            self.client.table("subscriptions").update(
                {"status": "past_due"}
            ).eq("stripe_subscription_id", subscription_id).execute()


# Singleton instance
subscription_service = SubscriptionService()
