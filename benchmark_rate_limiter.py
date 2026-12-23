
import asyncio
import statistics
import time

from redis.exceptions import RedisError

from app.services.rate_limiter import check_rate_limit


async def benchmark():
    organization_id = 999999
    total_requests = 2000
    target_rps = 200

    latencies = []
    errors = 0

    interval = 1 / target_rps

    print("Starting Redis rate limiter benchmark...")
    print(f"Target throughput: {target_rps} RPS")
    print(f"Total requests: {total_requests}")

    start_time = time.perf_counter()

    async def send_request():
        nonlocal errors

        request_start = time.perf_counter()

        try:
            await check_rate_limit(
                organization_id=organization_id,
                limit=total_requests + 100,
                window_seconds=60
            )
        except (RedisError, TimeoutError) as error:
            errors += 1
            print("Request failed:", error)

        request_end = time.perf_counter()
        latencies.append((request_end - request_start) * 1000)

    tasks = []

    for i in range(total_requests):
        scheduled_time = start_time + (i * interval)

        delay = scheduled_time - time.perf_counter()

        if delay > 0:
            await asyncio.sleep(delay)

        tasks.append(asyncio.create_task(send_request()))

    await asyncio.gather(*tasks)

    end_time = time.perf_counter()

    total_time = end_time - start_time
    successful_requests = len(latencies) - errors

    sorted_latencies = sorted(latencies)

    def percentile(values, percent):
        index = int((len(values) - 1) * percent / 100)
        return values[index]

    print("\n===== BENCHMARK RESULTS =====")
    print(f"Total time: {total_time:.2f} seconds")
    print(f"Successful requests: {successful_requests}")
    print(f"Failed requests: {errors}")
    print(f"Actual throughput: {successful_requests / total_time:.2f} RPS")

    if sorted_latencies:
        print(f"Average latency: {statistics.mean(sorted_latencies):.3f} ms")
        print(f"p50 latency: {percentile(sorted_latencies, 50):.3f} ms")
        print(f"p95 latency: {percentile(sorted_latencies, 95):.3f} ms")
        print(f"p99 latency: {percentile(sorted_latencies, 99):.3f} ms")
        print(f"Maximum latency: {max(sorted_latencies):.3f} ms")

    await asyncio.sleep(0.1)


if __name__ == "__main__":
    asyncio.run(benchmark())

