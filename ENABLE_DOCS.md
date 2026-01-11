# Enable API Documentation

## Problem

The `/docs` endpoint returns 404 because API documentation is disabled by default (requires `DEBUG=true`).

## Solution

I've updated your `.env` file to set `DEBUG=true`. 

**To apply the change, you need to restart your server:**

1. **Stop the current server** (Press `CTRL+C` in the terminal where it's running)

2. **Start it again:**
   ```powershell
   python -m uvicorn api.main:app --reload
   ```

## After Restart

Once restarted with `DEBUG=true`, these endpoints will be available:

- ✅ **Swagger UI**: http://localhost:8000/docs
- ✅ **ReDoc**: http://localhost:8000/redoc  
- ✅ **OpenAPI Schema**: http://localhost:8000/openapi.json

## What Changed

In your `.env` file:
```
DEBUG=true  (was: DEBUG=false)
```

## Note

- Set `DEBUG=true` for development (enables docs and detailed error messages)
- Set `DEBUG=false` for production (disables docs for security)
