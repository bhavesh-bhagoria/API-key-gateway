# Limitations and Known Gaps

This document records the current limitations of the API Key Gateway. It distinguishes implemented functionality from behavior that has not been fully verified.

## 1. Performance

### Redis rate-limiter benchmark

A direct benchmark of the Redis-backed rate-limiter function completed 2,000 operations at approximately 200 RPS:

| Metric | Result |
|---|---:|
| Throughput | 199.99 RPS |
| Average latency | 2.017 ms |
| P50 | 2.058 ms |
| P95 | 2.610 ms |
| P99 | 3.071 ms |
| Maximum | 6.418 ms |
| Errors | 0 |

The measured P95 is below the assignment target of 10 ms. However, this was a direct function benchmark from one process. It includes the Redis round trip and Lua execution, but it is not a full HTTP request measurement and does not independently prove limiter latency across all five API instances under distributed load.

### End-to-end HTTP load test

One 100-user Locust run reported:

| Metric | Result |
|---|---:|
| Throughput | 58 RPS |
| Average response time | 613.75 ms |
| Median response time | 660 ms |
| P95 | 1,200 ms |
| P99 | 1,200 ms |
| Failures | 0 |

The HTTP result is substantially slower than the direct Redis benchmark because a complete request also performs authentication, database access, monthly quota checks, usage recording, and response handling. These measurements are from different test paths and should not be compared as if they measured the same operation.

### Database row-lock contention

During a 100-user load test, PostgreSQL showed requests waiting on `Lock` events while selecting an organization row. The monthly quota implementation uses a row lock to coordinate concurrent usage checks and updates for the same organization.

This protects quota correctness but can serialize requests belonging to the same organization and reduce throughput. The locking behavior has not been redesigned because removing it without a concurrency-safe replacement could allow requests to exceed the monthly allowance.

A SQLAlchemy connection-pool adjustment was tested, but the observed HTTP performance became worse. The change was reverted to the original SQLAlchemy pool configuration. No performance improvement is claimed from that experiment.

## 2. API key rotation

The API includes a rotation endpoint:

`POST /admin/api-keys/{api_key_id}/rotate`

The endpoint's existence was confirmed, but the old-key overlap behavior has not been independently tested during this assignment walkthrough. Verify the service implementation and test both old and new keys before relying on a particular overlap period in production.

## 3. Usage accounting

Usage is persisted in PostgreSQL and exposed through the `/usage` endpoint. The endpoint was manually checked and returned the plan, monthly limit, used requests, and remaining requests.

The monthly period is implemented as a rolling period associated with the organization's `billing_period_start`; it should not be assumed to mean a calendar month.

The behavior of retries, client timeouts, and process crashes at every point in the request/recording flow has not been exhaustively tested. The current tests cover core quota and usage behavior, not every possible failure mode.

## 4. Security and deployment

- Customer API keys are stored as SHA-256 hashes, and a database query confirmed 64-character hash values rather than raw keys.
- A SHA-256 hash is suitable here only when API keys are generated with sufficient cryptographic randomness. Do not use human-chosen, low-entropy API keys.
- The local Docker setup is intended for development and demonstration, not direct production deployment.
- Production deployment should use HTTPS, managed secrets, restricted network access, database backups, monitoring, and a documented key-rotation process.
- Admin authentication currently uses a shared `X-Admin-Key` secret. A production system should consider individual operator identities, role-based access, audit logs, and stronger administrative access controls.
- Do not commit `.env` files or expose raw API keys in logs, screenshots, issue trackers, or source control.

## 5. Testing and automation

The automated tests cover Redis connectivity, concurrent rate limiting, monthly quota enforcement, and monthly usage reporting.

The following areas have not been fully demonstrated by the current test suite:
- API-key rotation overlap under concurrent requests.
- Full end-to-end load testing across all five API instances with detailed per-instance evidence.
- Recovery behavior for Redis or PostgreSQL outages.
- Exhaustive retry and crash consistency scenarios.
- A complete CI pipeline, unless a workflow is added under `.github/workflows/`.

## 6. Scope

This project is an educational API gateway implementation. It demonstrates multi-tenant API-key authentication, plan-based limits, shared Redis rate limiting, PostgreSQL usage records, and horizontal API scaling.

It is not yet a production-hardened API management platform. Production readiness would require additional operational controls, security review, observability, resilience testing, and more extensive concurrency testing.
