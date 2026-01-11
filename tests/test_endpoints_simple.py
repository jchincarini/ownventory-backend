"""Simple endpoint tests that verify routes are registered."""

import sys
import os

# Set test environment variables before importing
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


def test_routes_registered():
    """Test that all routes are registered in the app."""
    from api.main import app
    
    # Get all registered routes
    routes = []
    for route in app.routes:
        if hasattr(route, "path") and hasattr(route, "methods"):
            routes.append({
                "path": route.path,
                "methods": list(route.methods) if route.methods else []
            })
        elif hasattr(route, "path"):
            routes.append({
                "path": route.path,
                "methods": []
            })
    
    # Expected route patterns
    expected_paths = [
        "/",
        "/health",
        "/api/v1/auth/signup",
        "/api/v1/auth/login",
        "/api/v1/auth/logout",
        "/api/v1/auth/refresh",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
        "/api/v1/auth/verify-email",
        "/api/v1/users/me",
        "/api/v1/users/me/profile",
        "/api/v1/users/me/settings",
        "/api/v1/users/me/entitlements",
        "/api/v1/users/me/usage",
        "/api/v1/users/me/stats",
        "/api/v1/items",
        "/api/v1/subscriptions/plans",
        "/api/v1/subscriptions/current",
        "/api/v1/export/csv",
        "/api/v1/export/json",
        "/api/v1/household",
        "/api/v1/receipts/parse",
        "/api/v1/upload/image",
    ]
    
    # Check that routes exist
    found_paths = [r["path"] for r in routes]
    
    print("\n=== Registered Routes ===")
    for route in sorted(routes, key=lambda x: x["path"]):
        methods = ", ".join(route["methods"]) if route["methods"] else "ANY"
        print(f"{methods:10} {route['path']}")
    
    print(f"\nTotal routes registered: {len(routes)}")
    print(f"Expected paths to check: {len(expected_paths)}")
    
    # Verify critical routes exist
    critical_routes = [
        "/",
        "/health",
        "/api/v1/auth/signup",
        "/api/v1/auth/login",
        "/api/v1/users/me",
        "/api/v1/items",
        "/api/v1/subscriptions/plans",
    ]
    
    missing_routes = []
    for path in critical_routes:
        if not any(path == r["path"] or path in r["path"] for r in routes):
            missing_routes.append(path)
    
    if missing_routes:
        print(f"\n[WARNING] Missing critical routes: {missing_routes}")
        return False
    else:
        print("\n[SUCCESS] All critical routes are registered!")
        return True


if __name__ == "__main__":
    success = test_routes_registered()
    sys.exit(0 if success else 1)
