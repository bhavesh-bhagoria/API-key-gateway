# API Key Gateway

A multi-tenant API gateway built with **FastAPI, PostgreSQL, Redis, Docker Compose, and Nginx**. It authenticates customer API keys, applies organization-level rate limits and monthly usage limits, and records API usage.

## Features

- Organization and subscription-plan management.
- API key generation, authentication, rotation, and revocation.
- Raw API keys are returned when created; only their SHA-256 hashes are stored in PostgreSQL.
- Redis-backed rate limiting shared by multiple API instances.
- Monthly request allowance per organization.
- Usage reporting with used and remaining request counts.
- Five FastAPI instances behind an Nginx reverse proxy.
- PostgreSQL persistence and Alembic migrations.
- Automated tests for monthly quota, usage reporting, Redis connectivity, and concurrent rate limiting.

## Architecture

```text
                  Client
                    |
                    v
              Nginx :8000
                    |
          ---------------------
          |   Load balancing  |
          ---------------------
             |  |  |  |  |
             v  v  v  v  v
          FastAPI instances (5)
             |          |
             v          v
        PostgreSQL     Redis
        - organizations - shared rate-limit counters
        - plans
        - API key hashes
        - usage records
```

All API instances use the same PostgreSQL database and Redis instance. This allows organization data and rate-limit counters to be shared across instances.

## Technology stack

- Python / FastAPI
- SQLAlchemy
- PostgreSQL
- Redis (with an atomic Lua rate-limiting script)
- Nginx
- Docker Compose
- Pytest

## Run with Docker Compose

### 1. Configure environment variables

Create a local `.env` file in the project root. Use your own values; do not commit this file.

```env
DATABASE_URL=postgresql://gateway_user:YOUR_DB_PASSWORD@db:5432/api_gateway
ADMIN_API_KEY=replace_with_a_long_random_admin_secret
REDIS_HOST=redis
REDIS_PORT=6379
```

The exact database credentials must match the values configured for the PostgreSQL service in your `docker-compose.yml`.

### 2. Build and start the services

```bash
docker compose up -d --build --scale api=5
```

Check the services:

```bash
docker compose ps
```

### 3. Apply migrations and seed plans

Run these commands if your project setup does not already apply migrations automatically:

```bash
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
```

### 4. Check the application

```bash
curl http://localhost:8000/health
curl http://localhost:8000/health/db
```

Interactive API documentation is available at:

- http://localhost:8000/docs

## API usage

### Customer quote endpoint

Send the API key in the `X-API-Key` header:

```bash
curl -H "X-API-Key: YOUR_CUSTOMER_API_KEY" \
  http://localhost:8000/v1/quote
```

### Usage endpoint

```bash
curl -H "X-API-Key: YOUR_CUSTOMER_API_KEY" \
  http://localhost:8000/usage
```

The usage response includes the organization ID, plan, monthly limit, used requests, and remaining requests.

### Admin endpoints

Admin routes are protected with the `X-Admin-Key` header. The implemented routes include:

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/admin/organizations` | Create an organization |
| POST | `/admin/api-keys/` | Create an API key |
| POST | `/admin/api-keys/{api_key_id}/rotate` | Rotate an API key |
| POST | `/admin/api-keys/{api_key_id}/revoke` | Revoke an API key |

Example request header:

```bash
-H "X-Admin-Key: YOUR_ADMIN_API_KEY"
```

Use the interactive documentation at `/docs` to inspect the request schemas and required fields.

## Tests

Run the test suite in the project virtual environment:

```bash
pytest -v
```

The current automated tests cover:
- Monthly quota allows requests up to the configured limit and rejects the next request.
- Monthly usage reporting returns the expected count.
- Redis connectivity.
- Concurrent rate limiting allows only the configured number of requests.

## Performance evidence

A direct Redis rate-limiter benchmark was run at approximately **200 requests per second** for 2,000 operations:

| Metric | Result |
|---|---:|
| Actual throughput | 199.99 RPS |
| Average latency | 2.017 ms |
| P50 latency | 2.058 ms |
| P95 latency | 2.610 ms |
| P99 latency | 3.071 ms |
| Maximum latency | 6.418 ms |
| Failed operations | 0 |

This benchmark measures the rate-limiter function and Redis round trip from one benchmark process. It is not an end-to-end HTTP benchmark and does not, by itself, prove the same latency under distributed production traffic.

A separate 100-user HTTP load-test run reported 58 RPS, 613.75 ms average latency, 660 ms median, 1,200 ms P95, 1,200 ms P99, and zero failures. See `LIMITATIONS.md` for interpretation and known bottlenecks.

## Security notes

- Never commit `.env`, API keys, or database credentials.
- Customer API keys are shown only at creation time; store them securely.
- PostgreSQL stores key hashes rather than raw customer API keys.
- Use strong, unique secrets for `ADMIN_API_KEY` and database credentials.
- Use HTTPS and a managed secret store before deploying outside a trusted local environment.
- Restrict admin endpoints to trusted operators and rotate any secret that may have been exposed.
- Do not log authorization headers or raw API keys.

## Project structure

```text
app/
  api/          # FastAPI route handlers
  core/         # Configuration, security, Redis
  db/           # Database engine and sessions
  models/       # SQLAlchemy models
  schemas/      # Request and response schemas
  services/     # API-key, authentication, quota, and rate-limit logic
migrations/     # Alembic migrations
```

## Project status

This repository is an assignment / learning project. It demonstrates the main gateway features and a local multi-instance Docker deployment. Known limitations and items requiring further verification are documented in `LIMITATIONS.md`.
