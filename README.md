# Ownventory Backend API

Backend API for Ownventory - A home inventory management application.

## Features

- Authentication (email/password, OAuth)
- User management and profiles
- Inventory items CRUD with photo uploads
- Household sharing and member management
- Subscription management with Stripe
- Entitlements and usage tracking
- Export features (CSV, JSON, PDF)
- Receipt OCR/parsing
- File uploads to Supabase Storage

## Tech Stack

- **Framework**: FastAPI
- **Database**: Supabase (PostgreSQL)
- **Storage**: Supabase Storage
- **Authentication**: JWT
- **Payments**: Stripe
- **Language**: Python 3.13

## Setup

### Prerequisites

- Python 3.13+
- Docker and Docker Compose (optional, for local development)
- Supabase account and project
- Stripe account (for subscriptions)

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd ownventory-backend
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Copy `.env.example` to `.env` and fill in your configuration:
```bash
cp .env.example .env
```

5. Configure your `.env` file with:
   - Supabase credentials (URL, keys)
   - JWT secret
   - Stripe keys
   - Other configuration values

### Running Locally

#### Option 1: Docker Compose (Recommended)

```bash
docker-compose up
```

The API will be available at `http://localhost:8000`

#### Option 2: Direct Python

```bash
uvicorn api.main:app --reload
```

The API will be available at `http://localhost:8000`

### Database Migrations

Run Supabase migrations from the `migrations/` directory using the Supabase CLI or dashboard.

## API Documentation

When running in development mode (DEBUG=true), API documentation is available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Project Structure

```
ownventory-backend/
├── api/                  # API layer
│   ├── main.py          # FastAPI app entry point
│   └── routers/         # API route handlers
├── app/                  # Application layer
│   ├── config.py        # Configuration
│   ├── exceptions.py    # Custom exceptions
│   └── services/        # Business logic services
├── migrations/           # Database migrations
├── tests/                # Tests
├── Dockerfile           # Docker configuration
├── docker-compose.yml   # Docker Compose configuration
└── requirements.txt     # Python dependencies
```

## Environment Variables

See `.env.example` for all required environment variables.

Key variables:
- `SUPABASE_URL` - Supabase project URL
- `SUPABASE_ANON_KEY` - Supabase anonymous key
- `SUPABASE_SERVICE_ROLE_KEY` - Supabase service role key
- `JWT_SECRET` - Secret key for JWT tokens
- `STRIPE_SECRET_KEY` - Stripe secret key
- `STRIPE_WEBHOOK_SECRET` - Stripe webhook secret

## Development

### Running Tests

#### Run All Tests
```bash
pytest
```

#### Run Specific Test Files
```bash
# Basic endpoint tests
pytest tests/test_endpoints.py -v

# Integration tests
pytest tests/test_integration.py -v

# Route verification
python tests/test_endpoints_simple.py
```

#### Test Coverage
The test suite includes:
- ✅ Authentication endpoint tests
- ✅ Public endpoint tests
- ✅ Protected endpoint authorization tests
- ✅ Validation tests
- ✅ Error handling tests
- ✅ Route registration verification

### Code Formatting

```bash
black .
ruff check .
```

## License

MIT
