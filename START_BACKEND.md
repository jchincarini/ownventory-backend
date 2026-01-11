# Starting the Backend API

## Quick Start Command

### Option 1: Using Python module (Recommended if uvicorn not in PATH)
```bash
python -m uvicorn api.main:app --reload
```

### Option 2: Direct command (if uvicorn is installed and in PATH)
```bash
uvicorn api.main:app --reload
```

## Command Options

### Development (with auto-reload)
```bash
python -m uvicorn api.main:app --reload
```

### Production (without reload)
```bash
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
```

### Custom Port
```bash
python -m uvicorn api.main:app --reload --port 8001
```

## Troubleshooting

### If you get "uvicorn is not recognized"

**Solution 1: Use Python module syntax**
```bash
python -m uvicorn api.main:app --reload
```

**Solution 2: Install uvicorn globally**
```bash
pip install uvicorn[standard]
```

**Solution 3: Activate virtual environment first**
```bash
# Create virtual environment if it doesn't exist
python -m venv venv

# Activate it (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Activate it (Windows CMD)
venv\Scripts\activate.bat

# Then install dependencies
pip install -r requirements.txt

# Then run
python -m uvicorn api.main:app --reload
```

## Environment Setup

Before starting the backend, make sure you have:

1. **Environment variables** set up in a `.env` file:
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `SUPABASE_SERVICE_ROLE_KEY`
   - `JWT_SECRET`
   - `STRIPE_SECRET_KEY`
   - `STRIPE_WEBHOOK_SECRET`
   - `STRIPE_PRICE_PRO_MONTHLY`
   - `STRIPE_PRICE_PRO_YEARLY`

2. **Dependencies installed**:
   ```bash
   pip install -r requirements.txt
   ```

## Access Points

Once started, you can access:

- **API Root**: http://localhost:8000/
- **Health Check**: http://localhost:8000/health
- **API Documentation (Swagger)**: http://localhost:8000/docs
- **API Documentation (ReDoc)**: http://localhost:8000/redoc
- **OpenAPI Schema**: http://localhost:8000/openapi.json

## Docker Alternative

If using Docker:

```bash
docker-compose up
```

Or build and run:

```bash
docker build -t ownventory-backend .
docker run -p 8000:8000 --env-file .env ownventory-backend
```
