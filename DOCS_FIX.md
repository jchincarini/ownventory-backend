# Fix: API Documentation (404 on /docs)

## Issue

The `/docs` endpoint returns 404 because API documentation is only enabled when `DEBUG=true`.

## Solution

### Option 1: Set DEBUG environment variable (Quick Fix)

**Windows PowerShell:**
```powershell
$env:DEBUG = "true"
python -m uvicorn api.main:app --reload
```

**Windows CMD:**
```cmd
set DEBUG=true
python -m uvicorn api.main:app --reload
```

**Linux/Mac:**
```bash
export DEBUG=true
python -m uvicorn api.main:app --reload
```

### Option 2: Add to .env file (Recommended for Development)

Add this line to your `.env` file:
```
DEBUG=true
```

Then restart the server:
```bash
python -m uvicorn api.main:app --reload
```

### Option 3: Set in your environment permanently

Add to your system environment variables:
- Variable: `DEBUG`
- Value: `true`

## Verification

After setting DEBUG=true, the following endpoints will be available:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI Schema**: http://localhost:8000/openapi.json

## Notes

- In production, you should set `DEBUG=false` for security
- The debug setting also affects CORS origins (allows all origins when debug=true)
- Error messages will be more detailed when debug=true
