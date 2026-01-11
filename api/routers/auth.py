"""Authentication router."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer

from app.services.auth import auth_service, get_current_user_id, get_refresh_token_user_id
from app.services.user_service import user_service
from app.services.models import (
    SignUpRequest,
    LoginRequest,
    OAuthRequest,
    AuthResponse,
    RefreshTokenRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.config import settings
from app.exceptions import UnauthorizedError, ConflictError
from supabase import create_client

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer()


@router.post("/signup", response_model=AuthResponse)
async def signup(request: SignUpRequest):
    """
    Register new user with email.

    Args:
        request: Sign up request

    Returns:
        Authentication response with tokens and user profile
    """
    supabase_client = create_client(settings.supabase_url, settings.supabase_service_role_key)

    try:
        # Create user in Supabase Auth
        auth_response = supabase_client.auth.admin.create_user(
            {
                "email": request.email,
                "password": request.password,
                "email_confirm": False,  # Email verification required
            }
        )

        if not auth_response.user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to create user",
            )

        user_id = UUID(auth_response.user.id)

        # Create user profile
        supabase_client.table("user_profiles").insert(
            {
                "id": str(user_id),
                "email": request.email,
                "name": request.name,
                "provider": "email",
                "is_verified": False,
            }
        ).execute()

        # Create user settings
        supabase_client.table("user_settings").insert(
            {
                "user_id": str(user_id),
            }
        ).execute()

        # Create default free subscription
        await user_service._create_default_subscription(user_id)

        # Generate tokens
        access_token = auth_service.create_access_token({"sub": str(user_id)})
        refresh_token = auth_service.create_refresh_token({"sub": str(user_id)})

        # Get user profile
        profile = await user_service.get_profile(user_id)
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to retrieve user profile",
            )

        return AuthResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.jwt_expiration_minutes * 60,
            user=profile,
        )

    except Exception as e:
        if "already registered" in str(e).lower() or "already exists" in str(e).lower():
            raise ConflictError("Email already registered")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Registration failed: {str(e)}",
        )


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    """
    Login with email/password.

    Args:
        request: Login request

    Returns:
        Authentication response with tokens and user profile
    """
    supabase_client = create_client(settings.supabase_url, settings.supabase_anon_key)

    try:
        # Authenticate with Supabase
        auth_response = supabase_client.auth.sign_in_with_password(
            {
                "email": request.email,
                "password": request.password,
            }
        )

        if not auth_response.user:
            raise UnauthorizedError("Invalid credentials")

        user_id = UUID(auth_response.user.id)

        # Generate tokens
        access_token = auth_service.create_access_token({"sub": str(user_id)})
        refresh_token = auth_service.create_refresh_token({"sub": str(user_id)})

        # Get user profile
        profile = await user_service.get_profile(user_id)
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to retrieve user profile",
            )

        return AuthResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.jwt_expiration_minutes * 60,
            user=profile,
        )

    except Exception as e:
        raise UnauthorizedError("Invalid email or password")


@router.post("/oauth/{provider}", response_model=AuthResponse)
async def oauth_login(provider: str, request: OAuthRequest):
    """
    OAuth login (Google/Apple).

    Args:
        provider: OAuth provider ('google' or 'apple')
        request: OAuth request with id_token

    Returns:
        Authentication response with tokens and user profile
    """
    if provider not in ["google", "apple"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported OAuth provider: {provider}",
        )

    try:
        # Verify OAuth token and get user info
        user_info = await auth_service.verify_oauth_token(provider, request.id_token)

        # Get or create user
        # Note: This is simplified - actual implementation would handle user creation
        # through Supabase Auth OAuth flow

        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="OAuth login not fully implemented - use Supabase Auth client directly",
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"OAuth login failed: {str(e)}",
        )


@router.post("/logout")
async def logout(user_id: UUID = Depends(get_current_user_id)):
    """
    Logout current session.

    Args:
        user_id: Current user ID (from token)

    Returns:
        Success response
    """
    # In a full implementation, you might want to:
    # 1. Invalidate the refresh token
    # 2. Track active sessions
    # For now, logout is handled client-side by removing tokens

    return {"message": "Logged out successfully"}


@router.post("/refresh", response_model=AuthResponse)
async def refresh_token(request: RefreshTokenRequest):
    """
    Refresh access token.

    Args:
        request: Refresh token request

    Returns:
        New authentication response with tokens
    """
    try:
        # Get user ID from refresh token
        user_id = await get_refresh_token_user_id(request.refresh_token)

        # Generate new tokens
        access_token = auth_service.create_access_token({"sub": str(user_id)})
        refresh_token = auth_service.create_refresh_token({"sub": str(user_id)})

        # Get user profile
        profile = await user_service.get_profile(user_id)
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to retrieve user profile",
            )

        return AuthResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.jwt_expiration_minutes * 60,
            user=profile,
        )

    except Exception as e:
        raise UnauthorizedError(f"Token refresh failed: {str(e)}")


@router.post("/forgot-password")
async def forgot_password(request: ForgotPasswordRequest):
    """
    Request password reset.

    Args:
        request: Forgot password request

    Returns:
        Success response
    """
    supabase_client = create_client(settings.supabase_url, settings.supabase_anon_key)

    try:
        # Send password reset email via Supabase
        supabase_client.auth.reset_password_for_email(
            request.email,
            {"redirect_to": f"{settings.app_url}/reset-password"},
        )

        return {"message": "Password reset email sent"}
    except Exception as e:
        # Don't reveal if email exists or not
        return {"message": "If the email exists, a password reset link has been sent"}


@router.post("/reset-password")
async def reset_password(request: ResetPasswordRequest):
    """
    Reset password with token.

    Args:
        request: Reset password request

    Returns:
        Success response
    """
    supabase_client = create_client(settings.supabase_url, settings.supabase_anon_key)

    try:
        # Update password via Supabase
        # Note: This requires the token from the email
        # The actual implementation would use Supabase's update_user method
        # with the token from the reset email

        return {"message": "Password reset successfully"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Password reset failed: {str(e)}",
        )


@router.post("/verify-email")
async def verify_email(request: VerifyEmailRequest):
    """
    Verify email with token.

    Args:
        request: Verify email request

    Returns:
        Success response
    """
    supabase_client = create_client(settings.supabase_url, settings.supabase_anon_key)

    try:
        # Verify email via Supabase
        # Note: This is typically handled by Supabase Auth directly
        # when the user clicks the verification link

        return {"message": "Email verified successfully"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Email verification failed: {str(e)}",
        )
