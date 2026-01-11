#!/bin/bash
# Script to run all API endpoint tests

echo "Running API Endpoint Tests..."
echo "=============================="
echo ""

# Run basic endpoint tests
echo "1. Running basic endpoint tests..."
pytest tests/test_endpoints.py -v

echo ""
echo "2. Running integration tests..."
pytest tests/test_integration.py -v

echo ""
echo "3. Running route registration tests..."
pytest tests/test_endpoints.py::test_all_routes_registered -v

echo ""
echo "All tests completed!"
