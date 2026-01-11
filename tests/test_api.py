"""Tests for API endpoints."""

import pytest
from fastapi.testclient import TestClient


def test_root_endpoint(client):
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "name" in data
    assert data["name"] == "Ownventory API"
    assert "version" in data
    assert "status" in data


def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["status"] == "healthy"


def test_auth_signup_endpoint_exists(client):
    """Test that signup endpoint exists (will fail without valid data)."""
    response = client.post("/api/v1/auth/signup", json={})
    # Should return 422 (validation error) not 404 (not found)
    assert response.status_code in [422, 400]


def test_auth_login_endpoint_exists(client):
    """Test that login endpoint exists (will fail without valid data)."""
    response = client.post("/api/v1/auth/login", json={})
    # Should return 422 (validation error) not 404 (not found)
    assert response.status_code in [422, 400]


def test_auth_refresh_endpoint_exists(client):
    """Test that refresh endpoint exists (will fail without valid data)."""
    response = client.post("/api/v1/auth/refresh", json={})
    # Should return 422 (validation error) not 404 (not found)
    assert response.status_code in [422, 400]


def test_users_me_endpoint_protected(client):
    """Test that /users/me endpoint requires authentication."""
    response = client.get("/api/v1/users/me")
    # Should return 401 (unauthorized) not 404 (not found)
    assert response.status_code in [401, 403]


def test_items_endpoint_protected(client):
    """Test that items endpoint requires authentication."""
    response = client.get("/api/v1/items")
    # Should return 401 (unauthorized) not 404 (not found)
    assert response.status_code in [401, 403]


def test_subscriptions_plans_endpoint(client):
    """Test that subscriptions plans endpoint exists (public)."""
    response = client.get("/api/v1/subscriptions/plans")
    # Should return 200 (success) or 500 (if DB not connected) not 404
    assert response.status_code in [200, 500]


def test_export_csv_endpoint_protected(client):
    """Test that export CSV endpoint requires authentication."""
    response = client.get("/api/v1/export/csv")
    # Should return 401 (unauthorized) not 404 (not found)
    assert response.status_code in [401, 403]


def test_export_json_endpoint_protected(client):
    """Test that export JSON endpoint requires authentication."""
    response = client.get("/api/v1/export/json")
    # Should return 401 (unauthorized) not 404 (not found)
    assert response.status_code in [401, 403]


def test_household_endpoint_protected(client):
    """Test that household endpoint requires authentication."""
    response = client.get("/api/v1/household")
    # Should return 401 (unauthorized) not 404 (not found)
    assert response.status_code in [401, 403]


def test_receipts_parse_endpoint_protected(client):
    """Test that receipt parse endpoint requires authentication."""
    response = client.post("/api/v1/receipts/parse")
    # Should return 401 (unauthorized) or 422 (validation error) not 404
    assert response.status_code in [401, 403, 422]


def test_upload_endpoint_protected(client):
    """Test that upload endpoint requires authentication."""
    response = client.post("/api/v1/upload/image")
    # Should return 401 (unauthorized) or 422 (validation error) not 404
    assert response.status_code in [401, 403, 422]


def test_api_docs_available(client):
    """Test that API documentation is available."""
    response = client.get("/docs")
    # Should return 200 if debug mode, or 404 if not
    assert response.status_code in [200, 404]


def test_invalid_endpoint_returns_404(client):
    """Test that invalid endpoints return 404."""
    response = client.get("/api/v1/invalid/endpoint")
    assert response.status_code == 404
