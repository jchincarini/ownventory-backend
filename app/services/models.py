"""Pydantic models for the Ownventory API."""

from decimal import Decimal
from datetime import datetime, date
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


# ============================================================================
# ENUMS
# ============================================================================

class AuthProvider(str, Enum):
    """Authentication provider."""

    email = "email"
    google = "google"
    apple = "apple"


class Category(str, Enum):
    """Inventory item category."""

    electronics = "Electronics"
    furniture = "Furniture"
    clothing = "Clothing"
    appliances = "Appliances"
    jewelry = "Jewelry"
    sports = "Sports"
    other = "Other"


class WarrantyStatus(str, Enum):
    """Warranty status."""

    active = "active"
    expiring = "expiring"
    expired = "expired"
    none = "none"


class HouseholdRole(str, Enum):
    """Household member role."""

    owner = "owner"
    admin = "admin"
    member = "member"


class MemberStatus(str, Enum):
    """Household member status."""

    active = "active"
    pending = "pending"


class BillingInterval(str, Enum):
    """Subscription billing interval."""

    monthly = "monthly"
    yearly = "yearly"


class SubscriptionStatus(str, Enum):
    """Subscription status."""

    active = "active"
    canceled = "canceled"
    past_due = "past_due"
    trialing = "trialing"


class FeatureValueType(str, Enum):
    """Feature value type."""

    boolean = "boolean"
    integer = "integer"
    string = "string"


# ============================================================================
# USER MODELS
# ============================================================================

class UserProfile(BaseModel):
    """User profile model."""

    id: UUID
    email: str
    name: str
    avatar_url: Optional[str] = None
    provider: AuthProvider
    is_verified: bool = False
    created_at: datetime
    updated_at: datetime
    last_seen_at: Optional[datetime] = None


class UserSettings(BaseModel):
    """User settings model."""

    user_id: UUID
    push_notifications: bool = True
    email_notifications: bool = True
    dark_mode: bool = True
    biometric_enabled: bool = False
    language: str = "en"
    timezone: str = "UTC"
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    """User profile update request."""

    name: Optional[str] = None
    avatar_url: Optional[str] = None


class UserSettingsUpdate(BaseModel):
    """User settings update request."""

    push_notifications: Optional[bool] = None
    email_notifications: Optional[bool] = None
    dark_mode: Optional[bool] = None
    biometric_enabled: Optional[bool] = None
    language: Optional[str] = None
    timezone: Optional[str] = None


# ============================================================================
# SUBSCRIPTION MODELS
# ============================================================================

class SubscriptionPlan(BaseModel):
    """Subscription plan model."""

    id: UUID
    code: str
    name: str
    tagline: Optional[str] = None
    description: Optional[str] = None
    is_active: bool = True
    sort_order: int = 0


class SubscriptionPrice(BaseModel):
    """Subscription price model."""

    id: UUID
    plan_id: UUID
    unit_amount: int  # in cents
    currency: str = "usd"
    interval: BillingInterval
    stripe_price_id: Optional[str] = None


class SubscriptionWithPlan(BaseModel):
    """Subscription with plan and price details."""

    id: UUID
    user_id: UUID
    plan: SubscriptionPlan
    price: Optional[SubscriptionPrice] = None
    status: SubscriptionStatus
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    cancel_at_period_end: bool = False
    stripe_subscription_id: Optional[str] = None


class PlanFeature(BaseModel):
    """Plan feature definition."""

    code: str
    name: str
    value: str
    included: bool


class PlanWithPrices(BaseModel):
    """Plan with prices and features."""

    plan: SubscriptionPlan
    prices: list[SubscriptionPrice]
    features: list[PlanFeature]


# ============================================================================
# ENTITLEMENT MODELS
# ============================================================================

class UserEntitlement(BaseModel):
    """User entitlement for a single feature."""

    feature_code: str
    feature_name: str
    value: str
    value_type: FeatureValueType
    source: str  # "plan", "override", "default"
    unit: Optional[str] = None
    reset_period: Optional[str] = None


class UserEntitlements(BaseModel):
    """User entitlements collection."""

    user_id: UUID
    plan_code: str
    plan_name: str
    entitlements: list[UserEntitlement] = []


# ============================================================================
# USAGE MODELS
# ============================================================================

class UsageDaily(BaseModel):
    """Daily usage statistics."""

    feature_code: str
    usage_date: datetime
    current_usage: int
    limit: str  # "unlimited" or integer as string
    remaining: Optional[int] = None


class UsageMonthly(BaseModel):
    """Monthly usage statistics."""

    feature_code: str
    usage_month: str  # YYYY-MM format
    current_usage: int
    limit: str
    remaining: Optional[int] = None


class UserUsage(BaseModel):
    """User usage statistics."""

    user_id: UUID
    daily: list[UsageDaily] = []
    monthly: list[UsageMonthly] = []


# ============================================================================
# HOUSEHOLD MODELS
# ============================================================================

class HouseholdMember(BaseModel):
    """Household member model."""

    id: UUID
    user_id: Optional[UUID] = None  # None if pending invite
    household_id: UUID
    email: str
    name: Optional[str] = None
    avatar_url: Optional[str] = None
    role: HouseholdRole
    status: MemberStatus
    invited_by: UUID
    joined_at: Optional[datetime] = None
    created_at: datetime


class Household(BaseModel):
    """Household model."""

    id: UUID
    name: str
    owner_id: UUID
    created_at: datetime
    updated_at: datetime
    members: list[HouseholdMember] = []


class HouseholdInfo(BaseModel):
    """Household info for user response."""

    id: UUID
    name: str
    role: HouseholdRole
    member_count: int


# ============================================================================
# INVENTORY ITEM MODELS
# ============================================================================

class InventoryItem(BaseModel):
    """Inventory item model."""

    id: UUID
    user_id: UUID
    household_id: Optional[UUID] = None
    name: str
    category: Category
    purchase_date: date
    purchase_value: Decimal
    currency: str = "USD"
    has_warranty: bool = False
    warranty_expiration: Optional[date] = None
    serial_number: Optional[str] = None
    item_photo_url: str
    receipt_photo_url: str
    created_at: datetime
    updated_at: datetime


class InventoryItemCreate(BaseModel):
    """Inventory item creation request."""

    name: str = Field(..., min_length=1)
    category: Category
    purchase_date: date
    purchase_value: Decimal = Field(..., gt=0)
    currency: str = "USD"
    has_warranty: bool = False
    warranty_expiration: Optional[date] = None
    serial_number: Optional[str] = None
    item_photo_url: str = ""  # Can be empty, uploaded separately
    receipt_photo_url: str = ""  # Can be empty, uploaded separately


class InventoryItemUpdate(BaseModel):
    """Inventory item update request."""

    name: Optional[str] = Field(None, min_length=1)
    category: Optional[Category] = None
    purchase_date: Optional[date] = None
    purchase_value: Optional[Decimal] = Field(None, gt=0)
    currency: Optional[str] = None
    has_warranty: Optional[bool] = None
    warranty_expiration: Optional[date] = None
    serial_number: Optional[str] = None


class ItemsListParams(BaseModel):
    """Query parameters for items list endpoint."""

    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    category: Optional[Category] = None
    warranty_status: Optional[WarrantyStatus] = None
    sort_by: str = "created_at"  # created_at, name, purchase_date, purchase_value
    sort_order: str = "desc"  # asc, desc
    search: Optional[str] = None


class ItemsListResponse(BaseModel):
    """Items list response."""

    items: list[InventoryItem]
    total: int
    page: int
    page_size: int
    has_more: bool


class ExpiringParams(BaseModel):
    """Query parameters for expiring warranties."""

    days: int = Field(30, ge=1, le=365)


class ExpiringItemsResponse(BaseModel):
    """Expiring warranties response."""

    items: list[InventoryItem]
    total: int


# ============================================================================
# RECEIPT MODELS
# ============================================================================

class ReceiptMerchant(BaseModel):
    """Receipt merchant information."""

    name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None


class ReceiptLineItem(BaseModel):
    """Individual item on receipt."""

    description: str
    quantity: Optional[float] = None
    unit_price: Optional[Decimal] = None
    total_price: Optional[Decimal] = None


class ReceiptTotals(BaseModel):
    """Receipt totals."""

    subtotal: Optional[Decimal] = None
    tax: Optional[Decimal] = None
    tax_rate: Optional[Decimal] = None
    total: Optional[Decimal] = None
    currency: str = "USD"


class ParsedReceipt(BaseModel):
    """Parsed receipt data."""

    merchant: Optional[ReceiptMerchant] = None
    purchase_date: Optional[date] = None
    items: list[ReceiptLineItem] = []
    totals: ReceiptTotals
    payment_method: Optional[str] = None
    raw_text: Optional[str] = None  # Full OCR text if available
    confidence: Optional[float] = None  # OCR confidence score


# ============================================================================
# AUTHENTICATION MODELS
# ============================================================================

class SignUpRequest(BaseModel):
    """Sign up request."""

    email: EmailStr
    password: str = Field(..., min_length=8)
    name: str = Field(..., min_length=1)


class LoginRequest(BaseModel):
    """Login request."""

    email: EmailStr
    password: str


class OAuthRequest(BaseModel):
    """OAuth login request."""

    id_token: str


class AuthResponse(BaseModel):
    """Authentication response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: UserProfile


class RefreshTokenRequest(BaseModel):
    """Refresh token request."""

    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    """Forgot password request."""

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Reset password request."""

    token: str
    new_password: str = Field(..., min_length=8)


class VerifyEmailRequest(BaseModel):
    """Verify email request."""

    token: str


# ============================================================================
# USER RESPONSE MODELS
# ============================================================================

class UserResponse(BaseModel):
    """Full user response for /me endpoint."""

    profile: UserProfile
    settings: UserSettings
    subscription: SubscriptionWithPlan
    entitlements: UserEntitlements
    usage: UserUsage
    household: Optional[HouseholdInfo] = None


class DashboardStats(BaseModel):
    """Dashboard statistics."""

    total_items: int
    total_value: Decimal
    currency: str
    active_warranties: int
    expiring_soon: int  # next 30 days
    items_by_category: dict[str, int]


# ============================================================================
# HOUSEHOLD MODELS (Request/Response)
# ============================================================================

class InviteMemberRequest(BaseModel):
    """Invite household member request."""

    email: EmailStr
    role: HouseholdRole = HouseholdRole.member


class InviteResponse(BaseModel):
    """Invite response."""

    member: HouseholdMember
    invite_link: Optional[str] = None


class UpdateRoleRequest(BaseModel):
    """Update household member role request."""

    role: HouseholdRole


class AcceptInviteRequest(BaseModel):
    """Accept household invitation request."""

    invite_token: str


class CreateHouseholdRequest(BaseModel):
    """Create household request."""

    name: str = Field(..., min_length=1)


class UpdateHouseholdRequest(BaseModel):
    """Update household request."""

    name: str = Field(..., min_length=1)


# ============================================================================
# SUBSCRIPTION MODELS (Request/Response)
# ============================================================================

class PlansResponse(BaseModel):
    """Plans list response."""

    plans: list[PlanWithPrices]


class CheckoutRequest(BaseModel):
    """Create checkout session request."""

    price_id: UUID
    success_url: str
    cancel_url: str


class CheckoutResponse(BaseModel):
    """Checkout session response."""

    checkout_url: str
    session_id: str


class PortalResponse(BaseModel):
    """Billing portal response."""

    portal_url: str


# ============================================================================
# EXPORT MODELS
# ============================================================================

class ShareRequest(BaseModel):
    """Create shareable link request."""

    expires_in_days: Optional[int] = Field(None, ge=1, le=365)
    include_values: bool = True
    include_photos: bool = True


class ShareResponse(BaseModel):
    """Shareable link response."""

    share_token: str
    share_url: str
    expires_at: Optional[datetime] = None


class SharedItem(BaseModel):
    """Shared inventory item (public view)."""

    name: str
    category: Category
    purchase_date: Optional[date] = None
    purchase_value: Optional[Decimal] = None
    item_photo_url: Optional[str] = None
    warranty_status: WarrantyStatus


class SharedInventoryResponse(BaseModel):
    """Shared inventory response (public)."""

    owner_name: str
    created_at: datetime
    items: list[SharedItem]
    total_items: int
    total_value: Optional[Decimal] = None


# ============================================================================
# UPLOAD MODELS
# ============================================================================

class UploadResponse(BaseModel):
    """File upload response."""

    url: str
    key: str
    content_type: str
    size: int


# ============================================================================
# ERROR MODELS
# ============================================================================

class ErrorResponse(BaseModel):
    """Standard error response."""

    error: str
    message: str
    details: Optional[dict] = None


class FeatureNotAvailableErrorResponse(BaseModel):
    """Feature not available error response."""

    error: str = "feature_not_available"
    message: str
    feature_code: str
    upgrade_url: str = "/pricing"


class LimitReachedErrorResponse(BaseModel):
    """Limit reached error response."""

    error: str = "limit_reached"
    message: str
    feature_code: str
    current_usage: int
    limit: str  # "unlimited" or integer as string
    upgrade_url: str = "/pricing"
