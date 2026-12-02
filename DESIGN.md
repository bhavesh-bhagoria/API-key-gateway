## 1. Project Overview

The goal is to build a read-only Quotes API that allows developers to
retrieve dummy quote data using an API key.

The service controls which organizations can access the API and how many
requests they can make.

Each organization is assigned a subscription plan that defines:

-   A short-term rate limit.
-   A monthly request allowance.

The system must support multiple API instances behind a load balancer
while maintaining correct rate limits, secure API keys, and accurate
usage records.

## 2. Technology Stack

  Technology       Purpose
  ---------------- ------------------------------
  Python 3.11      Backend programming language
  FastAPI          API framework
  SQLAlchemy 2     Database interaction
  Alembic          Database migrations
  PostgreSQL 15    Persistent data storage
  Redis            Shared rate-limiting state
  pytest           Automated testing
  Ruff             Linting and formatting
  mypy             Static type checking
  Docker Compose   Local service orchestration

## 3. System Architecture

The application will run as multiple FastAPI instances behind a load
balancer.

All instances will share the same PostgreSQL database and Redis server.

### Overall architecture

``` mermaid
flowchart TD
    A[Customer Application] --> B[Load Balancer - Nginx]

    B --> C[FastAPI Instance 1]
    B --> D[FastAPI Instance 2]
    B --> E[FastAPI Instance 3]

    C --> F[(PostgreSQL)]
    D --> F
    E --> F

    C --> G[(Redis)]
    D --> G
    E --> G
```

Nginx is the proposed load-balancer implementation. The assignment
requires a load balancer but does not mandate a specific product.

### Request flow

1.  Developer sends a request with an API key.
2.  Load balancer forwards the request to an API instance.
3.  API validates the API key using its stored hash.
4.  API identifies the organization associated with the key.
5.  API checks the organization's subscription plan.
6.  Redis enforces the organization's short-term rate limit.
7.  PostgreSQL checks and records monthly usage.
8.  If the request is permitted, the API returns a quote.
9.  Usage information is available through the `/usage` endpoint.

### API request flow diagram

``` mermaid
flowchart TD
    A[Customer sends API request] --> B[Load Balancer]
    B --> C[FastAPI Instance]
    C --> D[Validate API Key]
    D --> E{Valid API Key?}

    E -- No --> F[Return 401 Unauthorized]
    E -- Yes --> G[Identify Organization]

    G --> H[Check Redis Rate Limit]
    H --> I{Within Rate Limit?}

    I -- No --> J[Return 429 Too Many Requests]
    I -- Yes --> K[Check Monthly Allowance in PostgreSQL]

    K --> L{Allowance Available?}
    L -- No --> M[Return 429 Too Many Requests]
    L -- Yes --> N[Retrieve Quote]

    N --> O[Record Usage in PostgreSQL]
    O --> P[Return Quote]
```

### Main components

-   **FastAPI:** Handles incoming API requests and business logic.
-   **PostgreSQL:** Stores organizations, plans, API keys, and durable
    usage information.
-   **Redis:** Maintains shared rate-limiting state across API
    instances.
-   **Load balancer:** Distributes incoming requests across API
    instances.

PostgreSQL is the source of truth for organizations, plans, keys, and
durable usage. Redis is used for short-term rate limiting, not as the
permanent usage database.

## 4. Organization and API Key Management

### Organizations

An organization represents a customer using the Quotes API.

Each organization:

-   Has a unique ID.
-   Is assigned one subscription plan.
-   Can have multiple API keys.
-   Has its own rate limit and monthly allowance.
-   Has organization-level usage records.

### API Keys

API keys are used to authenticate developers making requests.

The API key belongs to an organization, not an individual developer.

Multiple API keys can belong to the same organization. All keys
belonging to that organization share the same rate limit and monthly
allowance.

Creating additional keys does not increase the organization's quota.

### API Key Security

-   Generate keys using Python's `secrets` module.
-   Use high-entropy random API keys.
-   Store only SHA-256 hashes of API keys in PostgreSQL.
-   Never store or log original API keys.
-   Display the original key only once when it is created.
-   Reject invalid and revoked keys.

SHA-256 is suitable here because API keys are randomly generated
high-entropy credentials, unlike human-created passwords.

### Key Rotation

Operators are responsible for creating, rotating, and revoking API keys
in v1.

Rotation must not immediately invalidate the existing key.

The proposed process is:

1.  Operator generates a new API key.
2.  The old and new keys remain valid temporarily.
3.  Customer updates their application to use the new key.
4.  Operator revokes the old key.
5.  The old key can no longer authenticate requests.

Emergency revocation must take effect immediately.

Customers cannot independently create, rotate, or revoke keys in v1.

## 5. Subscription Plans

Each organization is assigned one subscription plan.

Plans define two limits:

1.  Short-term rate limit.
2.  Monthly request allowance.

### Proposed plans

The following values are initial examples and can be changed by
operators.

  Plan           Requests per minute   Monthly allowance
  ------------ --------------------- -------------------
  Basic                            5               1,000
  Pro                             30              10,000
  Enterprise                     100             100,000

Plan limits will be stored in PostgreSQL rather than hardcoded in
application logic.

Operators can update plan configurations without deploying new
application code.

### Plan Changes

Operators can change an organization's assigned plan.

Plan changes take effect immediately.

Previously accumulated usage is preserved when a plan changes.

For example, if an organization has used 500 requests out of its Basic
allowance and upgrades to Pro, its existing usage remains 500. The new
plan's limits apply immediately.

Changing a plan does not reset the usage counter.

## 6. Rate Limiting

The service will use a sliding-window rate-limiting algorithm backed by
Redis.

The rate limit applies at the organization level, not the individual
API-key level.

All API keys belonging to the same organization share one rate limit.

### Why sliding window?

A fixed-window algorithm can allow customers to send a large burst of
requests around window boundaries.

A sliding window considers requests made during the previous configured
time interval.

This provides more consistent rate limiting.

### Redis

Redis provides shared rate-limit state across all FastAPI instances.

The implementation must use atomic Redis operations so simultaneous
requests handled by different instances cannot exceed the organization's
configured limit.

A Lua script or another suitable atomic Redis operation will be
considered.

### Redis rate-limiting flow diagram

``` mermaid
flowchart TD
    A[Request reaches FastAPI Instance] --> B[Identify Organization]
    B --> C[Send request to shared Redis]

    C --> D[Execute Atomic Lua Script]
    D --> E[Remove expired timestamps]
    E --> F[Count requests in last 60 seconds]

    F --> G{Count below limit?}

    G -- Yes --> H[Add request timestamp]
    H --> I[Allow Request]

    G -- No --> J[Reject Request]
    J --> K[Return HTTP 429]
```

### Rate Limit Exceeded

When an organization exceeds its rate limit, the API returns:

-   HTTP status `429 Too Many Requests`.
-   A `Retry-After` response header.
-   A clear JSON response explaining when another request can be made.

Example:

``` json
{
  "detail": "Rate limit exceeded. Please retry later.",
  "retry_after": 12
}
```

The retry time must be calculated from the rate-limiter state rather
than using a hardcoded value.

## 7. Monthly Usage Allowance

Each organization has a fixed 30-day usage period.

The period starts when the organization is assigned its plan.

At the end of the 30-day period, a new usage period begins and the
monthly allowance resets.

This is a fixed 30-day period, not a calendar-month period or a rolling
30-day window.

### Example

If an organization receives its plan on December 15:

-   First period: December 15 to January 14.
-   Second period: January 14 to February 13.

The exact period boundaries will be stored using timestamps in UTC.

### Monthly Limit Exceeded

When the organization reaches its monthly allowance, further quote
requests are rejected until the next usage period begins.

The response will include:

-   HTTP status `429 Too Many Requests`.
-   A `Retry-After` header indicating the time until the next usage
    period.
-   A clear JSON error message.

The monthly allowance and short-term rate limit are separate
restrictions. Both must be checked before serving a quote.

## 8. Usage Tracking

Usage information must remain accurate across multiple instances,
application restarts, and request retries.

PostgreSQL will store durable usage information.

Redis will not be the permanent source of usage records.

### Usage Recording

The proposed approach is to maintain:

-   Individual usage records for request history.
-   An aggregate usage counter for efficient usage reporting.

Each successfully served quote request must have a corresponding durable
usage record.

The usage record and aggregate counter update must happen in the same
PostgreSQL transaction.

This prevents the record and counter from becoming inconsistent if one
database operation fails.

### Request Processing

1.  Authenticate the API key.
2.  Identify the organization.
3.  Check the short-term rate limit.
4.  Check the monthly allowance.
5.  Retrieve the quote.
6.  Record the successful request and update the usage counter in a
    database transaction.
7.  Commit the transaction before returning the successful response.

If the transaction fails, the service must not return a successful quote
response that has not been durably accounted for.

### Handling Retries

The service must avoid duplicate usage increments when an operation is
retried internally.

A request identifier and a database uniqueness constraint can help
ensure that the same logical request is not recorded twice.

An optional client-provided idempotency key is a proposed solution for
identifying retries of the same logical request. Its exact behavior
needs confirmation.

The definition of a successfully served request and the behavior when a
server crashes after committing usage but before the client receives the
response must be clarified.

### Usage Reports

The `/usage` endpoint will return organization-level usage information.

It should include:

-   Total requests used in the current period.
-   Remaining monthly allowance.
-   Current plan.
-   Usage period start and end dates.
-   Usage history over time.

All API keys belonging to an organization contribute to the same usage
information.

Operators can view usage across organizations, while customers can view
only their own organization's usage.

## 9. API Contract

The following endpoints are required by the assignment.

### GET /v1/quote

Protected endpoint that returns a dummy quote.

Authentication:

``` http
Authorization: Bearer <api_key>
```

The request must pass authentication, rate-limit, and monthly-allowance
checks.

### Admin endpoint to create an API key

Proposed endpoint:

``` http
POST /admin/organizations/{organization_id}/keys
```

Only authorized operators can create API keys.

The original key is returned only once.

### GET /usage

Protected endpoint that returns usage information for the organization
associated with the supplied API key.

Authentication:

``` http
Authorization: Bearer <api_key>
```

The organization ID is derived from the validated API key. The customer
does not supply an organization ID to access usage.

### Additional endpoints

Other endpoints may be introduced for operator functionality, such as:

-   Creating organizations.
-   Creating and updating plans.
-   Rotating API keys.
-   Revoking API keys.
-   Viewing organization usage.

These endpoints are part of the proposed design and do not replace the
fixed API contract.

## 10. Database Design

The initial database will contain the following entities.

### organizations

| Column | Purpose |
|---|---|
| id | Unique organization ID |
| name | Organization name |
| plan_id | Assigned subscription plan |
| created_at | Creation timestamp |

### plans

| Column | Purpose |
|---|---|
| id | Unique plan ID |
| name | Plan name |
| rate_limit | Maximum requests per minute |
| monthly_allowance | Maximum requests per 30-day period |

### api_keys

| Column | Purpose |
|---|---|
| id | Unique key ID |
| organization_id | Associated organization |
| key_hash | SHA-256 hash |
| created_at | Creation timestamp |
| revoked_at | Revocation timestamp, nullable |

Additional fields may be introduced for key rotation and expiration.

### usage_periods

| Column | Purpose |
|---|---|
| id | Unique period ID |
| organization_id | Associated organization |
| start_at | Period start |
| end_at | Period end |
| request_count | Total requests in the period |

### usage_records

| Column | Purpose |
|---|---|
| id | Unique usage record ID |
| organization_id | Associated organization |
| request_id | Unique request identifier |
| endpoint | Requested endpoint |
| created_at | Request timestamp |
| status | Request outcome |

The database schema may be refined during implementation, but it must preserve the relationships and data-integrity guarantees described above.


## 11. Security Considerations

-   Store API key hashes, never original keys.
-   Use high-entropy random API keys.
-   Never expose API keys in logs or error responses.
-   Validate API keys before allowing protected operations.
-   Derive the organization from the validated API key.
-   Never trust a customer-supplied organization ID for authorization.
-   Use separate authentication and authorization for operator
    endpoints.
-   Ensure customers cannot view another organization's usage.
-   Revoke compromised keys immediately.
-   Use environment variables for secrets and database credentials.
-   Restrict access to Redis and PostgreSQL.
-   Use parameterized database operations through SQLAlchemy.

## 12. Multi-Instance Consistency

The service will run multiple FastAPI instances behind a load balancer.

All instances will share:

-   PostgreSQL for persistent application data.
-   Redis for rate-limiting state.

Local in-memory counters will not be used for rate limiting because each
instance would maintain separate counters.

Redis operations must be atomic to prevent concurrent requests across
different instances from bypassing limits.

Monthly usage updates will be protected by PostgreSQL transactions and
appropriate database constraints.

## 13. Guarantees and Testing Strategy

The assignment requires evidence for four guarantees.

### Guarantee 1: Correct limits across multiple instances

Test the service with multiple FastAPI instances running simultaneously.

Send concurrent requests to different instances using the same
organization's API key.

Verify that the combined number of accepted requests never exceeds the
configured rate limit or monthly allowance.

### Guarantee 2: Stolen database dump reveals no usable keys

Create API keys and inspect the stored database records.

Verify that only hashes are stored and that the original API keys cannot
be recovered from the database dump.

### Guarantee 3: Accurate usage across restarts and retries

Test successful requests, database failures, internal retries, and
application restarts.

Verify that usage records and aggregate counters remain consistent.

Test duplicate request identifiers to ensure the same logical operation
is not counted twice.

Document the exact definition of a served request and the behavior of
ambiguous network failures.

### Guarantee 4: Limiter overhead under 10ms p95 at 200 RPS

Measure the API's performance at 200 requests per second.

Record limiter overhead at the 95th percentile.

Identify at least one real performance bottleneck, make an optimization,
and repeat the benchmark.

Include before-and-after measurements and the optimization performed.

## 14. Assumptions

The assignment does not specify every product behavior. The following
assumptions will guide the initial implementation:

1.  The API returns dummy quote data and does not support modifying
    quotes.
2.  An organization represents one customer.
3.  An organization can have multiple API keys.
4.  All keys belonging to an organization share its plan limits and
    usage.
5.  Operators manage organization and API-key creation, rotation, and
    revocation in v1.
6.  Customers authenticate using their organization's API key.
7.  Customers can view only their own organization's usage.
8.  Usage periods last a fixed 30 days, starting when a plan is
    assigned.
9.  Plan changes take effect immediately without resetting accumulated
    usage.
10. Plan limits are configurable by operators.
11. The proposed Basic, Pro, and Enterprise values are initial examples,
    not fixed requirements.
12. PostgreSQL is the source of truth for durable usage.
13. Redis is used for shared short-term rate limiting.
14. Usage is recorded before a successful quote response is returned.
15. Operator authentication will be separate from customer API-key
    authentication.

## 15. Open Questions for the Client

The following questions should be clarified before or during
implementation:

1.  Does "monthly allowance" mean a calendar month, a fixed 30-day
    period, or a rolling 30-day window?
2.  Should failed requests count toward the monthly allowance?
3.  Should a request that passes the rate limit but fails due to an
    internal server error count as usage?
4.  Should clients provide an idempotency key so network retries do not
    create duplicate usage records?
5.  What grace period should be allowed when rotating API keys?
6.  Should plan upgrades and downgrades both take effect immediately?
7.  Should a plan change preserve the current usage, or should any plan
    changes reset it?
8.  What should happen if Redis becomes unavailable?
9.  What authentication mechanism should operators use?
10. How long should detailed usage records be retained?

## 16. Alternatives Considered and Rejected

  -----------------------------------------------------------------------
  Alternative                         Reason for rejection
  ----------------------------------- -----------------------------------
  In-memory rate-limit counters       Different instances would maintain
                                      separate counters, allowing limits
                                      to be bypassed.

  PostgreSQL-only short-term rate     Redis is better suited to frequent,
  limiting                            low-latency rate-limit operations.

  Redis-only usage storage            Usage would not have the required
                                      durable database-backed history.

  Storing original API keys           A stolen database dump would expose
                                      usable credentials.

  Using organization ID supplied by   Could allow unauthorized access to
  the customer for authorization      another organization's data.

  Fixed-window rate limiting          Can allow bursts around window
                                      boundaries.

  Calendar-month usage periods        Does not align each customer's
                                      allowance with its own plan start
                                      date under our chosen assumption.

  Rolling 30-day usage window         More complex than a fixed 30-day
                                      subscription period for this
                                      initial design.

  Separate limits for each API key    Would allow organizations to
                                      increase their effective quota by
                                      creating more keys.
  -----------------------------------------------------------------------

## 17. Implementation Priorities

The implementation will follow these stages:

1.  Set up the project, Docker Compose, PostgreSQL, Redis, and database
    migrations.
2.  Implement organizations, plans, and API-key management.
3.  Implement API-key authentication.
4.  Implement Redis-based sliding-window rate limiting.
5.  Implement fixed 30-day usage tracking.
6.  Implement the required API endpoints.
7.  Implement usage reporting.
8.  Write tests for security, consistency, retries, and multiple
    instances.
9.  Benchmark limiter overhead at 200 RPS.
10. Identify and fix one performance bottleneck, then benchmark again.
11. Add CI checks for pytest, Ruff, and mypy.

------------------------------------------------------------------------

**Design principle:** Correctness, security, and consistency across
multiple application instances take priority over premature
optimization.
