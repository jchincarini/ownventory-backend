"""Subscriptions router for subscription management endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request, Header, status
from fastapi.responses import JSONResponse

from app.services.auth import get_current_user_id
from app.services.subscription_service import subscription_service
from app.services.models import (
    PlansResponse,
    PlanWithPrices,
    SubscriptionWithPlan,
    CheckoutRequest,
    CheckoutResponse,
    PortalResponse,
)

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


@router.get("/plans", response_model=PlansResponse)
async def get_plans():
    """
    List all available subscription plans (public endpoint).

    Returns:
        Plans response with prices and features
    """
    plans = await subscription_service.get_plans()
    return PlansResponse(plans=plans)


@router.get("/current", response_model=SubscriptionWithPlan)
async def get_current_subscription(user_id: UUID = Depends(get_current_user_id)):
    """
    Get current subscription.

    Args:
        user_id: Current user ID (from token)

    Returns:
        Current subscription with plan and price
    """
    subscription = await subscription_service.get_current_subscription(user_id)
    if not subscription:
        raise Exception("Subscription not found")
    return subscription


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout(
    request: CheckoutRequest,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Create Stripe checkout session.

    Args:
        request: Checkout request
        user_id: Current user ID (from token)

    Returns:
        Checkout response with URL and session ID
    """
    result = await subscription_service.create_checkout_session(
        user_id,
        request.price_id,
        request.success_url,
        request.cancel_url,
    )
    return CheckoutResponse(
        checkout_url=result["checkout_url"],
        session_id=result["session_id"],
    )


@router.post("/portal", response_model=PortalResponse)
async def create_portal(
    return_url: str,
    user_id: UUID = Depends(get_current_user_id),
):
    """
    Create Stripe customer portal session.

    Args:
        return_url: Return URL after portal
        user_id: Current user ID (from token)

    Returns:
        Portal response with URL
    """
    result = await subscription_service.create_portal_session(user_id, return_url)
    return PortalResponse(portal_url=result["portal_url"])


@router.post("/cancel")
async def cancel_subscription(user_id: UUID = Depends(get_current_user_id)):
    """
    Cancel subscription (mark for cancellation at period end).

    Args:
        user_id: Current user ID (from token)

    Returns:
        Success response
    """
    await subscription_service.cancel_subscription(user_id)
    return JSONResponse(content={"message": "Subscription will be canceled at period end"})


@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(..., alias="stripe-signature"),
):
    """
    Handle Stripe webhook events.

    Args:
        request: HTTP request
        stripe_signature: Stripe signature header

    Returns:
        Processing result
    """
    payload = await request.body()
    result = await subscription_service.handle_webhook(payload, stripe_signature)
    return result
