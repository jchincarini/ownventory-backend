# PowerShell script to run all API endpoint tests

Write-Host "Running API Endpoint Tests..."
Write-Host "=============================="
Write-Host ""

# Run basic endpoint tests
Write-Host "1. Running basic endpoint tests..."
pytest tests/test_endpoints.py -v

Write-Host ""
Write-Host "2. Running integration tests..."
pytest tests/test_integration.py -v

Write-Host ""
Write-Host "3. Running route registration tests..."
pytest tests/test_endpoints.py::test_all_routes_registered -v

Write-Host ""
Write-Host "All tests completed!"
