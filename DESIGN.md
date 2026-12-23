# API Key Gateway — Design Document

## 1. Project Overview

The goal of this project is to build a read-only Quotes API that allows developers to retrieve dummy quote data using an API key.

The service controls which organizations can access the API and how many requests they can make.

Each organization is assigned a subscription plan that defines:

- A short-term rate limit.
- A monthly request allowance.

The system supports multiple FastAPI instances behind a load balancer while maintaining shared rate limits, secure API keys, and persistent usage records.

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Backend programming language |
| FastAPI | API framework |
| SQLAlchemy 2 | Database interaction |
| Alembic | Database migrations |
| PostgreSQL 16 | Persistent data storage |
| Redis 7 | Shared rate-limiting state |
| Nginx | Load balancing |
| pytest | Automated testing |
| Ruff | Linting |
| mypy | Static type checking |
| Docker Compose | Local service orchestration |

## 3. System Architecture

The application runs multiple FastAPI instances behind an Nginx load balancer.

All instances share the same PostgreSQL database and Redis server.

### Overall architecture

```mermaid
flowchart TD
    A[Customer Application] --> B[Nginx Load Balancer]

    B --> C[FastAPI Instance 1]
    B --> D[FastAPI Instance 2]
    B --> E[FastAPI Instance 3]
    B --> F[FastAPI Instance 4]
    B --> G[FastAPI Instance 5]

    C --> H[(PostgreSQL)]
    D --> H
    E --> H
    F --> H
    G --> H

    C --> I[(Redis)]
    D --> I
    E --> I
    F --> I
    G --> I
```

### Request flow

1. The developer sends a request with an API key.
2. Nginx forwards the request to a FastAPI instance.
3. The API validates the API key using its stored hash.
4. The API identifies the associated organization and subscription plan.
5. Redis checks the organization's short-term rate limit.
6. PostgreSQL checks the monthly allowance and records usage.
7. If the request is permitted, the API returns a quote.
8. The customer can retrieve usage information through `/usage`.

### Main components

- **FastAPI:** Handles incoming API requests and business logic.
- **PostgreSQL:** Stores organizations, plans, API keys, and durable usage records.
- **Redis:** Maintains shared rate-limiting state across API instances.
- **Nginx:** Distributes incoming requests across FastAPI instances.

PostgreSQL is the source of truth for persistent application data and usage records. Redis is used for short-term rate limiting, not permanent usage storage.

## 4. Organization and API Key Management

### Organizations

An organization represents a customer using the Quotes API.

Each organization:

- Has a unique ID.
- Is assigned one subscription plan.
- Can have multiple API keys.
- Has its own rate limit and monthly allowance.
- Has organization-level usage records.

Organizations can be activated or deactivated by operators.

### API Keys

API keys authenticate developers making requests.

An API key belongs to an organization, not an individual developer.

Multiple API keys can belong to the same organization. All keys belonging to that organization share the same rate limit and monthly allowance.

Creating additional keys does not increase the organization's quota.

### API Key Security

- Generate keys using Python's `secrets` module.
- Use high-entropy random API keys.
- Store only SHA-256 hashes of API keys in PostgreSQL.
- Never store or log original API keys.
- Display the original key only once when it is created.
- Reject invalid, revoked, inactive, and expired keys.

SHA-256 is suitable here because API keys are randomly generated high-entropy credentials, unlike human-created passwords.

### Key Rotation

Operators are responsible for creating, rotating, and revoking API keys.

The rotation process is:

1. The operator generates a new API key.
2. The old key remains valid temporarily.
3. The customer updates their application to use the new key.
4. The operator revokes the old key.
5. The old key can no longer authenticate requests.

The implementation provides a temporary overlap period during rotation.

Emergency revocation takes effect on the next authentication attempt.

### API-Key Caching Decision

API-key authentication is performed against PostgreSQL on every request.

Authentication results are not cached.

This ensures that:

- Revoked API keys are rejected on the next authentication attempt.
- Deactivated organizations are rejected on the next authentication attempt.
- Expired API keys are checked on every authentication attempt.

Caching could reduce database queries, but it introduces cache invalidation complexity and may delay API-key revocation.

For the current implementation, immediate revocation is preferred over reducing authentication database queries.

Caching may be considered in the future if profiling demonstrates a need and reliable cache invalidation is implemented.

## 5. Subscription Plans

Each organization is assigned one subscription plan.

Plans define two limits:

1. Short-term rate limit.
2. Monthly request allowance.

### Initial plans

The following values are seeded into PostgreSQL:

| Plan | Requests per minute | Monthly allowance |
|---|---:|---:|
| Basic | 5 | 1,000 |
| Pro | 30 | 10,000 |
| Enterprise | 100 | 100,000 |

Plan limits are stored in PostgreSQL rather than hardcoded in application logic.

Operators can change an organization's assigned plan.

### Plan Changes

Plan changes take effect immediately.

Previously accumulated usage is preserved when an organization changes plans.

For example, if an organization has used 500 requests under the Basic plan and upgrades to Pro, its existing usage remains 500. The new plan limits apply immediately.

Changing a plan does not reset the usage counter.

## 6. Rate Limiting

The service uses a fixed-window rate-limiting algorithm backed by Redis.

The rate limit applies at the organization level, not the individual API-key level.

All API keys belonging to the same organization share one rate limit.

### Fixed-Window Algorithm

The implementation uses a 60-second fixed window.

The first request starts the window. Redis maintains a counter for the organization during that window.

Each allowed request increments the counter atomically using a Redis Lua script.

Once the configured limit is reached, additional requests are rejected until the window expires.

The counter expires after 60 seconds. A request after expiration starts a new window.

Unlike a sliding-window algorithm, a fixed-window algorithm can allow bursts around window boundaries.

### Redis and Atomic Operations

Redis provides shared rate-limit state across all FastAPI instances.

The implementation uses an atomic Lua script to ensure simultaneous requests cannot exceed the configured limit due to race conditions.

Because all instances use the same Redis counter, requests handled by different instances contribute to the same organization-level limit.

### Rate-Limiting Flow

```mermaid
flowchart TD
    A[Request reaches FastAPI] --> B[Identify Organization]
    B --> C[Execute Redis Lua Script]
    C --> D[Read Organization Counter]
    D --> E{Counter below limit?}

    E -- Yes --> F[Increment Counter]
    F --> G[Allow Request]

    E -- No --> H[Reject Request]
    H --> I[Return HTTP 429]

    C --> J{Redis Available?}
    J -- No --> K[Return HTTP 503]
```

### Rate Limit Exceeded

When an organization exceeds its rate limit, the API returns:

- HTTP status `429 Too Many Requests`.
- A `Retry-After` response header.
- A JSON response explaining when another request can be made.

Example:

```json
{
  "detail": "Rate limit exceeded. Please retry later.",
  "retry_after": 12
}
```

The retry time is calculated from the rate-limiter state rather than using a hardcoded value.

### Redis Unavailable

Redis is required for enforcing short-term rate limits.

If Redis becomes unavailable, the API fails closed and returns:

- HTTP status `503 Service Unavailable`.
- A JSON error explaining that the rate-limiting service is temporarily unavailable.

The API does not bypass rate limiting when Redis is unavailable.

This prevents requests from being accepted without enforcing the organization's configured limits.

## 7. Monthly Usage Allowance

Each organization has a fixed 30-day usage period.

The period starts when the organization is assigned its plan.

At the end of the 30-day period, a new usage period begins and the monthly allowance resets.

This is a fixed 30-day period, not a calendar-month period or a rolling 30-day window.

The organization stores its billing period start timestamp in PostgreSQL.

### Example

If an organization receives its plan on December 15:

- First period: December 15 to January 14.
- Second period: January 14 to February 13.

Period calculations use UTC timestamps.

### Monthly Limit Exceeded

When the organization reaches its monthly allowance, further quote requests are rejected until the next usage period begins.

The response includes:

- HTTP status `429 Too Many Requests`.
- A `Retry-After` header.
- A JSON error explaining that the monthly allowance has been reached.

The monthly allowance and short-term rate limit are separate restrictions. Both must be checked before a quote is returned.

## 8. Usage Tracking

PostgreSQL stores durable usage information.

Redis is not used as the permanent source of usage records.

### Usage Records

The implementation maintains individual usage records in PostgreSQL.

Each usage record contains:

- A unique record ID.
- The organization ID.
- The API key ID.
- The request timestamp.

The current implementation calculates monthly usage using a database count over the organization's usage records for the active billing period.

A separate `usage_periods` table and aggregate usage counter are not currently implemented.

### Request Processing

The quote request follows this sequence:

1. Authenticate the API key.
2. Identify the organization and its subscription plan.
3. Check the short-term rate limit in Redis.
4. Check the monthly allowance in PostgreSQL.
5. Record the request in PostgreSQL if the allowance permits it.
6. Return the quote.

The synchronous PostgreSQL usage operation is executed in a worker thread so it does not block FastAPI's asynchronous event loop.

The database session is closed after the usage operation.

### Handling Retries and Idempotency

The current implementation does not use a `request_id` field or a client-provided idempotency key.

Therefore, it does not guarantee that repeated client requests representing the same logical operation will be counted only once.

If idempotent request processing becomes a requirement, a request identifier and database uniqueness constraint can be introduced in a future implementation.

The behavior of a server crash after usage is committed but before the client receives the response remains an area for future improvement.

### Usage Reports

The `/usage` endpoint returns organization-level usage information.

The response includes:

- Organization ID.
- Current plan.
- Monthly request limit.
- Requests used in the current period.
- Remaining monthly allowance.

All API keys belonging to an organization contribute to the same usage information.

The organization ID is derived from the authenticated API key. Customers cannot request another organization's usage by supplying an organization ID.

## 9. API Contract

The following endpoints are implemented or provided as part of the operator API.

### GET /v1/quote

Protected endpoint that returns a dummy quote.

Authentication header:

```http
X-API-Key: <api_key>
```

The request must pass:

- API-key authentication.
- Organization-level rate limiting.
- Monthly usage allowance checks.

Possible responses include:

| Status | Meaning |
|---|---|
| 200 | Quote returned successfully |
| 401 | API key missing or invalid |
| 429 | Rate limit or monthly allowance exceeded |
| 503 | Redis rate-limiting service unavailable |

### GET /usage

Protected endpoint that returns usage information for the organization associated with the supplied API key.

Authentication header:

```http
X-API-Key: <api_key>
```

The customer cannot supply an organization ID to access another organization's usage.

### POST /admin/organizations

Creates an organization.

Only authorized operators can access this endpoint.

### POST /admin/api-keys

Creates an API key for an organization.

The original key is returned only once.

### POST /admin/api-keys/{api_key_id}/rotate

Rotates an existing API key.

The old key remains valid temporarily according to the rotation overlap period.

### POST /admin/api-keys/{api_key_id}/revoke

Revokes an API key.

The revoked key is rejected on subsequent authentication attempts.

### PUT /admin/organizations/{organization_id}/plan

Changes an organization's subscription plan.

### Operator Authentication

Operator endpoints use a separate admin authentication mechanism through the `X-Admin-Key` header.

Customer API keys cannot be used to access operator endpoints.

## 10. Database Design

The implementation uses PostgreSQL with SQLAlchemy models and Alembic migrations.

The following tables are implemented.

### organizations

| Column | Purpose |
|---|---|
| id | Unique organization ID |
| name | Organization name |
| plan_id | Assigned subscription plan |
| is_active | Organization activation status |
| created_at | Creation timestamp |
| billing_period_start | Start of the current 30-day usage period |

### plans

| Column | Purpose |
|---|---|
| id | Unique plan ID |
| name | Plan name |
| requests_per_minute | Maximum requests per minute |
| monthly_request_limit | Maximum requests per 30-day period |

### api_keys

| Column | Purpose |
|---|---|
| id | Unique key ID |
| organization_id | Associated organization |
| key_prefix | Non-secret key prefix |
| key_hash | SHA-256 hash |
| label | Key label |
| is_active | Key activation status |
| revoked_at | Revocation timestamp, nullable |
| expires_at | Expiration timestamp, nullable |

### usage_records

| Column | Purpose |
|---|---|
| id | Unique usage record ID |
| organization_id | Associated organization |
| api_key_id | API key used for the request |
| created_at | Request timestamp |

A composite index on `organization_id` and `created_at` supports organization-level usage queries.

### Database Design Limitations

The following proposed features are not part of the current schema:

- A separate `usage_periods` table.
- A `request_id` field for idempotency.
- An aggregate usage counter.
- Endpoint-level usage history.
- Stored request outcome/status information.

These can be introduced if future requirements need them.

## 11. Security Considerations

- Store API-key hashes, never original keys.
- Use high-entropy random API keys.
- Never expose API keys in logs or error responses.
- Validate API keys before allowing protected operations.
- Derive the organization from the validated API key.
- Never trust a customer-supplied organization ID for authorization.
- Use separate authentication and authorization for operator endpoints.
- Ensure customers cannot view another organization's usage.
- Revoke compromised keys immediately.
- Use environment variables for secrets and database credentials.
- Restrict access to Redis and PostgreSQL.
- Use parameterized database operations through SQLAlchemy.
- Do not bypass rate limiting when Redis is unavailable.

## 12. Multi-Instance Consistency

The service runs multiple FastAPI instances behind Nginx.

All instances share:

- PostgreSQL for persistent application data.
- Redis for rate-limiting state.

Local in-memory counters are not used for rate limiting because each instance would maintain separate counters.

Redis Lua operations ensure that concurrent requests across instances use the same atomic rate-limit counter.

Monthly usage is stored in PostgreSQL and calculated using the organization's usage records.

## 13. Guarantees and Testing Strategy

The assignment identifies important correctness and performance guarantees.

### Guarantee 1: Correct Limits Across Multiple Instances

Run multiple FastAPI instances simultaneously.

Send concurrent requests using the same organization's API key.

Verify that all instances share the same Redis rate-limit counter and enforce the organization's configured limit.

### Guarantee 2: Stolen Database Dump Reveals No Usable Keys

Create API keys and inspect their stored database records.

Verify that only hashes are stored and that original API keys are not recoverable from the database dump.

### Guarantee 3: Accurate Usage Across Restarts and Retries

Test successful requests, database failures, and application restarts.

Verify that usage records persist across application restarts.

The current implementation does not provide request-level idempotency, so duplicate client retries may create additional usage records. This limitation must be considered when evaluating retry behavior.

### Guarantee 4: Rate-Limiter Performance

The original performance target is limiter overhead below 10 ms p95 at 200 requests per second.

Performance measurements should distinguish rate-limiter execution time from total API response time.

Any performance optimization should be supported by before-and-after measurements.

The current Redis benchmark and API load-test results should be documented separately. The 200 RPS target should not be claimed as achieved without a corresponding benchmark.

## 14. Assumptions

The following assumptions guide the implementation:

1. The API returns dummy quote data and does not support modifying quotes.
2. An organization represents one customer.
3. An organization can have multiple API keys.
4. All keys belonging to an organization share its plan limits and usage.
5. Operators manage organization and API-key creation, rotation, and revocation.
6. Customers authenticate using their organization's API key.
7. Customers can view only their own organization's usage.
8. Usage periods last a fixed 30 days, starting when a plan is assigned.
9. Plan changes take effect immediately without resetting accumulated usage.
10. Plan limits are configurable by operators.
11. The Basic, Pro, and Enterprise values are initial examples.
12. PostgreSQL is the source of truth for durable usage.
13. Redis is used for shared short-term rate limiting.
14. Redis unavailability causes requests to fail closed with HTTP 503.
15. API-key authentication is checked against PostgreSQL on every request.
16. Operator authentication is separate from customer API-key authentication.

## 15. Open Questions and Future Improvements

The following areas may require clarification or additional implementation:

1. Should failed requests count toward the monthly allowance?
2. Should clients provide an idempotency key so network retries do not create duplicate usage records?
3. Should usage history include endpoint and request status information?
4. Should a separate usage-period table or aggregate counter be introduced for reporting?
5. What should the long-term retention policy for detailed usage records be?
6. Should API-key authentication caching be considered if profiling identifies it as a bottleneck?
7. Should the usage endpoint support historical usage reports?

Redis failure behavior and API-key caching decisions have already been documented in this design.

## 16. Alternatives Considered

| Alternative | Reason for rejection |
|---|---|
| In-memory rate-limit counters | Different instances would maintain separate counters, allowing limits to be bypassed. |
| PostgreSQL-only short-term rate limiting | Redis is better suited to frequent, low-latency rate-limit operations. |
| Redis-only usage storage | Usage requires durable database-backed records. |
| Storing original API keys | A stolen database dump would expose usable credentials. |
| Using organization ID supplied by customers for authorization | Could allow unauthorized access to another organization's data. |
| Sliding-window rate limiting | A fixed-window algorithm was selected for the current implementation because it is simpler to implement using an atomic Redis counter. |
| Calendar-month usage periods | Do not align each customer's allowance with its own plan start date under the chosen assumption. |
| Rolling 30-day usage window | More complex than a fixed 30-day subscription period for this initial design. |
| Separate limits for each API key | Would allow organizations to increase their effective quota by creating more keys. |
| API-key authentication caching | Could delay revocation and organization deactivation unless cache invalidation is handled reliably. |

## 17. Implementation Priorities

The implementation follows these stages:

1. Set up the project, Docker Compose, PostgreSQL, Redis, and database migrations.
2. Implement organizations, plans, and API-key management.
3. Implement API-key authentication.
4. Implement Redis-based fixed-window rate limiting.
5. Implement fixed 30-day usage tracking.
6. Implement the required API endpoints.
7. Implement usage reporting.
8. Add tests for security, consistency, retries, and multiple instances.
9. Profile database operations and rate-limiter performance.
10. Identify and fix performance bottlenecks based on measurements.
11. Add CI checks for pytest, Ruff, and mypy.

---

**Design principle:** Correctness, security, and consistency across multiple application instances take priority over premature optimization.