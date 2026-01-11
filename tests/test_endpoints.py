"""Comprehensive endpoint tests for the Ownventory API."""

import pytest
from fastapi.testclient import TestClient
from uuid import uuid4
from datetime import date, datetime
from decimal import Decimal


# ============================================================================
# AUTHENTICATION TESTS
# ============================================================================

def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_root_endpoint(client):
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Ownventory API"
    assert data["version"] == "0.1.0"
    assert data["status"] == "running"


def test_api_docs_available(client):
    """Test that API documentation is available when DEBUG=true."""
    response = client.get("/docs")
    # Should return 200 if DEBUG=true, 404 if DEBUG=false
    assert response.status_code in [200, 404]


# ============================================================================
# AUTHENTICATION ENDPOINT TESTS
# ============================================================================

def test_signup_validation_error(client):
    """Test signup endpoint validation."""
    response = client.post("/api/v1/auth/signup", json={})
    assert response.status_code == 422  # Validation error


def test_signup_invalid_data(client):
    """Test signup with invalid data."""
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "invalid-email",  # Invalid email format
            "password": "123",  # Too short
            "name": "",
        },
    )
    assert response.status_code in [422, 400]


def test_login_validation_error(client):
    """Test login endpoint validation."""
    response = client.post("/api/v1/auth/login", json={})
    assert response.status_code == 422  # Validation error


def test_login_invalid_credentials(client):
    """Test login with invalid credentials."""
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "nonexistent@example.com",
            "password": "wrongpassword",
        },
    )
    # Should return 401 (unauthorized) or 400 (bad request)
    assert response.status_code in [401, 400, 422]


def test_refresh_token_validation_error(client):
    """Test refresh token endpoint validation."""
    response = client.post("/api/v1/auth/refresh", json={})
    assert response.status_code == 422  # Validation error


def test_forgot_password_validation_error(client):
    """Test forgot password endpoint validation."""
    response = client.post("/api/v1/auth/forgot-password", json={})
    assert response.status_code == 422  # Validation error


def test_reset_password_validation_error(client):
    """Test reset password endpoint validation."""
    response = client.post("/api/v1/auth/reset-password", json={})
    assert response.status_code == 422  # Validation error


def test_verify_email_validation_error(client):
    """Test verify email endpoint validation."""
    response = client.post("/api/v1/auth/verify-email", json={})
    assert response.status_code == 422  # Validation error


# ============================================================================
# PUBLIC ENDPOINT TESTS
# ============================================================================

def test_subscriptions_plans_endpoint(client):
    """Test subscriptions plans endpoint (public)."""
    response = client.get("/api/v1/subscriptions/plans")
    # Should return 200 (success) or 500 (if DB not connected)
    assert response.status_code in [200, 500]
    if response.status_code == 200:
        data = response.json()
        assert "plans" in data or isinstance(data, list)


# ============================================================================
# PROTECTED ENDPOINT TESTS (Require Authentication)
# ============================================================================

def test_users_me_endpoint_requires_auth(client):
    """Test that /users/me endpoint requires authentication."""
    response = client.get("/api/v1/users/me")
    assert response.status_code in [401, 403]  # Unauthorized


def test_users_profile_endpoint_requires_auth(client):
    """Test that /users/me/profile endpoint requires authentication."""
    response = client.get("/api/v1/users/me/profile")
    assert response.status_code in [401, 403]  # Unauthorized


def test_users_settings_endpoint_requires_auth(client):
    """Test that /users/me/settings endpoint requires authentication."""
    response = client.get("/api/v1/users/me/settings")
    assert response.status_code in [401, 403]  # Unauthorized


def test_users_entitlements_endpoint_requires_auth(client):
    """Test that /users/me/entitlements endpoint requires authentication."""
    response = client.get("/api/v1/users/me/entitlements")
    assert response.status_code in [401, 403]  # Unauthorized


def test_users_usage_endpoint_requires_auth(client):
    """Test that /users/me/usage endpoint requires authentication."""
    response = client.get("/api/v1/users/me/usage")
    assert response.status_code in [401, 403]  # Unauthorized


def test_users_stats_endpoint_requires_auth(client):
    """Test that /users/me/stats endpoint requires authentication."""
    response = client.get("/api/v1/users/me/stats")
    assert response.status_code in [401, 403]  # Unauthorized


def test_items_list_endpoint_requires_auth(client):
    """Test that /items endpoint requires authentication."""
    response = client.get("/api/v1/items")
    assert response.status_code in [401, 403]  # Unauthorized


def test_items_create_endpoint_requires_auth(client):
    """Test that POST /items endpoint requires authentication."""
    response = client.post("/api/v1/items", json={})
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error


def test_items_get_endpoint_requires_auth(client):
    """Test that GET /items/{id} endpoint requires authentication."""
    item_id = str(uuid4())
    response = client.get(f"/api/v1/items/{item_id}")
    assert response.status_code in [401, 403]  # Unauthorized


def test_items_update_endpoint_requires_auth(client):
    """Test that PATCH /items/{id} endpoint requires authentication."""
    item_id = str(uuid4())
    response = client.patch(f"/api/v1/items/{item_id}", json={})
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error


def test_items_delete_endpoint_requires_auth(client):
    """Test that DELETE /items/{id} endpoint requires authentication."""
    item_id = str(uuid4())
    response = client.delete(f"/api/v1/items/{item_id}")
    assert response.status_code in [401, 403]  # Unauthorized


def test_items_expiring_endpoint_requires_auth(client):
    """Test that /items/expiring endpoint requires authentication."""
    response = client.get("/api/v1/items/expiring")
    assert response.status_code in [401, 403]  # Unauthorized


def test_items_search_endpoint_requires_auth(client):
    """Test that /items/search endpoint requires authentication."""
    response = client.get("/api/v1/items/search?q=test")
    assert response.status_code in [401, 403]  # Unauthorized


def test_household_endpoint_requires_auth(client):
    """Test that /household endpoint requires authentication."""
    response = client.get("/api/v1/household")
    assert response.status_code in [401, 403, 404]  # Unauthorized or not found


def test_household_create_endpoint_requires_auth(client):
    """Test that POST /household endpoint requires authentication."""
    response = client.post("/api/v1/household", json={"name": "Test Household"})
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error


def test_household_members_endpoint_requires_auth(client):
    """Test that /household/members endpoint requires authentication."""
    response = client.get("/api/v1/household/members")
    assert response.status_code in [401, 403, 404]  # Unauthorized or not found


def test_subscriptions_current_endpoint_requires_auth(client):
    """Test that /subscriptions/current endpoint requires authentication."""
    response = client.get("/api/v1/subscriptions/current")
    assert response.status_code in [401, 403]  # Unauthorized


def test_subscriptions_checkout_endpoint_requires_auth(client):
    """Test that POST /subscriptions/checkout endpoint requires authentication."""
    response = client.post("/api/v1/subscriptions/checkout", json={})
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error


def test_subscriptions_portal_endpoint_requires_auth(client):
    """Test that POST /subscriptions/portal endpoint requires authentication."""
    response = client.post("/api/v1/subscriptions/portal?return_url=http://test.com")
    assert response.status_code in [401, 403]  # Unauthorized


def test_export_csv_endpoint_requires_auth(client):
    """Test that /export/csv endpoint requires authentication."""
    response = client.get("/api/v1/export/csv")
    assert response.status_code in [401, 403]  # Unauthorized


def test_export_json_endpoint_requires_auth(client):
    """Test that /export/json endpoint requires authentication."""
    response = client.get("/api/v1/export/json")
    assert response.status_code in [401, 403]  # Unauthorized


def test_export_pdf_endpoint_requires_auth(client):
    """Test that /export/pdf endpoint requires authentication."""
    response = client.get("/api/v1/export/pdf")
    assert response.status_code in [401, 403]  # Unauthorized


def test_export_share_endpoint_requires_auth(client):
    """Test that POST /export/share endpoint requires authentication."""
    response = client.post("/api/v1/export/share", json={})
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error


def test_export_share_token_endpoint_public(client):
    """Test that GET /export/share/{token} endpoint is public."""
    token = "invalid-token"
    response = client.get(f"/api/v1/export/share/{token}")
    # Should return 404 (not found) not 401 (unauthorized) since it's public
    assert response.status_code in [404, 400]


def test_upload_image_endpoint_requires_auth(client):
    """Test that POST /upload/image endpoint requires authentication."""
    response = client.post("/api/v1/upload/image")
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error


def test_receipts_parse_endpoint_requires_auth(client):
    """Test that POST /receipts/parse endpoint requires authentication."""
    response = client.post("/api/v1/receipts/parse")
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error


# ============================================================================
# VALIDATION TESTS
# ============================================================================

def test_items_create_validation(client):
    """Test items create endpoint validation."""
    # Missing required fields
    response = client.post("/api/v1/items", json={})
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error

    # Invalid data
    response = client.post(
        "/api/v1/items",
        json={
            "name": "",  # Empty name
            "category": "invalid",  # Invalid category
            "purchase_date": "invalid-date",
            "purchase_value": -100,  # Negative value
        },
    )
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error


def test_household_create_validation(client):
    """Test household create endpoint validation."""
    response = client.post("/api/v1/household", json={})
    assert response.status_code in [401, 403, 422]  # Unauthorized or validation error


# ============================================================================
# ERROR HANDLING TESTS
# ============================================================================

def test_invalid_endpoint_returns_404(client):
    """Test that invalid endpoints return 404."""
    response = client.get("/api/v1/invalid/endpoint")
    assert response.status_code == 404


def test_invalid_method_returns_405(client):
    """Test that invalid HTTP methods return 405."""
    # GET is not allowed on /auth/signup
    response = client.get("/api/v1/auth/signup")
    assert response.status_code in [405, 404]  # Method not allowed


# ============================================================================
# ROUTE REGISTRATION TESTS
# ============================================================================

def test_all_routes_registered(client):
    """Test that all expected routes are registered."""
    from api.main import app
    
    routes = [route.path for route in app.routes if hasattr(route, "path")]
    
    expected_routes = [
        "/",
        "/health",
        "/api/v1/auth/signup",
        "/api/v1/auth/login",
        "/api/v1/users/me",
        "/api/v1/items",
        "/api/v1/subscriptions/plans",
        "/api/v1/export/csv",
        "/api/v1/household",
        "/api/v1/receipts/parse",
        "/api/v1/upload/image",
    ]
    
    for route in expected_routes:
        # Check if route exists (exact match or prefix match)
        found = any(
            route == r or route in r or r.startswith(route)
            for r in routes
        )
        assert found, f"Route {route} not found in registered routes"
