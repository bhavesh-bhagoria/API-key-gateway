# Performance Benchmark

## Objective

Measure the impact of replacing the monthly `COUNT(*)` usage query with a stored monthly usage counter.

## Before Optimization

| Metric | Result |
|---|---:|
| Throughput | 58 RPS |
| Average response time | 613.75 ms |
| Median response time | 660 ms |
| P95 | 1,200 ms |
| P99 | 1,200 ms |
| Failures | 0 |

## After Optimization

| Metric | Result |
|---|---:|
| Total requests | 8,824 |
| Throughput | 147.38 RPS |
| Average response time | 26.39 ms |
| Median response time | 21 ms |
| P95 | 61 ms |
| P99 | 120 ms |
| Maximum response time | 209 ms |
| Failures | 0 |

## Comparison

| Metric | Before | After |
|---|---:|---:|
| Throughput | 58 RPS | 147.38 RPS |
| Average response | 613.75 ms | 26.39 ms |
| Median response | 660 ms | 21 ms |
| P95 | 1,200 ms | 61 ms |
| P99 | 1,200 ms | 120 ms |
| Failures | 0 | 0 |

## Optimization Applied

The previous implementation executed a PostgreSQL `COUNT(*)` query against `usage_records` for every monthly quota check.

The optimized implementation:

- Added `monthly_used_requests` to the organizations table.
- Backfilled existing counters from usage records.
- Reads the stored counter instead of executing `COUNT(*)` on every request.
- Uses `SELECT FOR UPDATE` to protect concurrent quota checks.
- Updates the counter and inserts the usage record in the same database transaction.
- Resets the counter when the 30-day billing period advances.

## Results

- Throughput increased from 58 to 147.38 requests per second.
- Average response time decreased from 613.75 ms to 26.39 ms.
- P95 response time decreased from 1,200 ms to 61 ms.
- No request failures were recorded in either benchmark.

**Note:** These results are specific to this test environment and workload. They should not be treated as a guarantee of production performance.

