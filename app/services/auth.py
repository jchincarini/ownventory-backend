"""Authentication service for JWT, password hashing, and OAuth verification."""

from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from supabase import create_client, Client

from app.config import settings
from app.exceptions import UnauthorizedError

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT security scheme
security = HTTPBearer()


class AuthService:
    """Service for authentication operations."""

    def __init__(self):
        """Initialize auth service."""
        self._supabase_client: Client | None = None

    @property
    def supabase_client(self) -> Client:
        """Get Supabase client (lazy initialization)."""
        if self._supabase_client is None:
            self._supabase_client = create_client(
                settings.supabase_url,
                settings.supabase_service_role_key,
            )
        return self._supabase_client

    def hash_password(self, password: str) -> str:
        """
        Hash a password using bcrypt.

        Args:
            password: Plain text password

        Returns:
            Hashed password
        """
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        Verify a password against a hash.

        Args:
            plain_password: Plain text password
            hashed_password: Hashed password

        Returns:
            True if password matches, False otherwise
        """
        return pwd_context.verify(plain_password, hashed_password)

    def create_access_token(self, data: dict, expires_delta: Optional[timedelta] = None) -> str:
        """
        Create a JWT access token.

        Args:
            data: Data to encode in the token
            expires_delta: Optional expiration time delta

        Returns:
            Encoded JWT token
        """
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=settings.jwt_expiration_minutes)

        to_encode.update({"exp": expire, "type": "access"})
        encoded_jwt = jwt.encode(
            to_encode,
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        return encoded_jwt

    def create_refresh_token(self, data: dict) -> str:
        """
        Create a JWT refresh token.

        Args:
            data: Data to encode in the token

        Returns:
            Encoded JWT refresh token
        """
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=settings.jwt_refresh_expiration_days)
        to_encode.update({"exp": expire, "type": "refresh"})
        encoded_jwt = jwt.encode(
            to_encode,
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        return encoded_jwt

    def decode_token(self, token: str) -> dict:
        """
        Decode and verify a JWT token.

        Args:
            token: JWT token to decode

        Returns:
            Decoded token payload

        Raises:
            UnauthorizedError: If token is invalid or expired
        """
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret,
                algorithms=[settings.jwt_algorithm],
            )
            return payload
        except JWTError as e:
            raise UnauthorizedError(f"Invalid token: {str(e)}")

    def verify_oauth_token(self, provider: str, id_token: str) -> dict:
        """
        Verify OAuth token from provider (Google/Apple).

        Args:
            provider: OAuth provider ('google' or 'apple')
            id_token: ID token from provider

        Returns:
            User information from token

        Raises:
            HTTPException: If token verification fails
        """
        # This is a placeholder - actual implementation depends on provider
        # For Google, use google-auth library
        # For Apple, use PyJWT with Apple's public keys
        # For now, we'll use Supabase Auth which handles OAuth

        try:
            if provider == "google":
                # Verify Google token using Supabase Auth
                # In production, you would verify the token with Google
                # For now, we'll rely on Supabase Auth handling
                response = self.supabase_client.auth.sign_in_with_id_token(
                    {"provider": "google", "token": id_token}
                )
                return response
            elif provider == "apple":
                # Verify Apple token using Supabase Auth
                response = self.supabase_client.auth.sign_in_with_id_token(
                    {"provider": "apple", "token": id_token}
                )
                return response
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported OAuth provider: {provider}",
                )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"OAuth token verification failed: {str(e)}",
            )


# Singleton instance
auth_service = AuthService()


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> UUID:
    """
    Dependency to get current user ID from JWT token.

    Args:
        credentials: HTTP Bearer credentials

    Returns:
        User ID as UUID

    Raises:
        UnauthorizedError: If token is invalid or missing
    """
    if not credentials:
        raise UnauthorizedError("Missing authentication token")

    token = credentials.credentials
    payload = auth_service.decode_token(token)

    # Verify token type
    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Token missing user ID")

    try:
        return UUID(user_id)
    except ValueError:
        raise UnauthorizedError("Invalid user ID format")


async def get_refresh_token_user_id(token: str) -> UUID:
    """
    Get user ID from refresh token.

    Args:
        token: Refresh token

    Returns:
        User ID as UUID

    Raises:
        UnauthorizedError: If token is invalid
    """
    payload = auth_service.decode_token(token)

    # Verify token type
    if payload.get("type") != "refresh":
        raise UnauthorizedError("Invalid token type")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Token missing user ID")

    try:
        return UUID(user_id)
    except ValueError:
        raise UnauthorizedError("Invalid user ID format")
