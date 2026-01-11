"""Pytest configuration and fixtures."""

import os
import pytest
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient

# Set test environment variables before importing the app
os.environ.setdefault("SUPABASE_URL", "https://test.supabase.co")
os.environ.setdefault("SUPABASE_ANON_KEY", "test-anon-key")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-key-for-testing-purposes-only")
os.environ.setdefault("STRIPE_SECRET_KEY", "sk_test_test")
os.environ.setdefault("STRIPE_WEBHOOK_SECRET", "whsec_test")
os.environ.setdefault("STRIPE_PRICE_PRO_MONTHLY", "price_test_monthly")
os.environ.setdefault("STRIPE_PRICE_PRO_YEARLY", "price_test_yearly")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("DEBUG", "true")


@pytest.fixture
def client():
    """Create test client."""
    from api.main import app
    return TestClient(app)


@pytest.fixture
def mock_user_id():
    """Mock user ID for testing."""
    from uuid import uuid4
    return uuid4()


@pytest.fixture
def mock_jwt_token():
    """Mock JWT token for testing."""
    return "mock-jwt-token"


@pytest.fixture(autouse=True)
def mock_supabase_client():
    """Mock Supabase client to avoid actual database calls."""
    with patch("supabase.create_client") as mock:
        mock_client = Mock()
        mock.return_value = mock_client
        yield mock_client
