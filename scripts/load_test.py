"""Async load test script for measuring read (redirect) and write (create URL) throughput."""

import argparse
import asyncio
import statistics
import time
from collections import Counter

import httpx


async def _run_batch(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    total_requests: int,
    concurrency: int,
    payload_fn=None,
) -> tuple[float, list[float], Counter]:
    semaphore = asyncio.Semaphore(concurrency)
    latencies_ms: list[float] = []
    statuses: Counter = Counter()

    async def one_request(idx: int) -> None:
        async with semaphore:
            start = time.perf_counter()
            try:
                if method == "POST":
                    resp = await client.post(url, json=payload_fn(idx))
                else:
                    resp = await client.get(url, follow_redirects=False)
                statuses[resp.status_code] += 1
            except Exception as exc:
                statuses[f"error:{type(exc).__name__}"] += 1
            finally:
                latencies_ms.append((time.perf_counter() - start) * 1000.0)

    wall_start = time.perf_counter()
    await asyncio.gather(*(one_request(i) for i in range(total_requests)))
    wall_seconds = time.perf_counter() - wall_start
    return wall_seconds, latencies_ms, statuses


def _print_report(label: str, total: int, wall_s: float, latencies: list[float], statuses: Counter) -> None:
    rps = total / wall_s if wall_s > 0 else 0.0
    sorted_lat = sorted(latencies)
    p50 = statistics.median(sorted_lat) if sorted_lat else 0.0
    p95 = sorted_lat[int(0.95 * (len(sorted_lat) - 1))] if sorted_lat else 0.0
    p99 = sorted_lat[int(0.99 * (len(sorted_lat) - 1))] if sorted_lat else 0.0
    print(f"\n=== {label} ===")
    print(f"Requests   : {total}")
    print(f"Total time : {wall_s:.2f}s")
    print(f"Throughput : {rps:.1f} req/s")
    print(f"Latency ms : p50={p50:.2f}ms  p95={p95:.2f}ms  p99={p99:.2f}ms")
    print(f"Statuses   : {dict(statuses)}")


async def main() -> None:
    parser = argparse.ArgumentParser(description="URL Shortener load test")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Target base URL")
    parser.add_argument("--reads", type=int, default=10000, help="Number of read (redirect) requests")
    parser.add_argument("--writes", type=int, default=1000, help="Number of write (create) requests")
    parser.add_argument("--concurrency", type=int, default=200, help="Max concurrent in-flight requests")
    args = parser.parse_args()

    limits = httpx.Limits(max_connections=args.concurrency, max_keepalive_connections=args.concurrency)
    async with httpx.AsyncClient(base_url=args.base_url, limits=limits, timeout=10.0) as client:
        # Seed one short URL for the read benchmark
        seed = await client.post("/api/v1/urls", json={"long_url": "https://example.com/perf-target"})
        seed.raise_for_status()
        short_code = seed.json()["data"]["short_code"]

        read_wall, read_lat, read_statuses = await _run_batch(
            client=client,
            method="GET",
            url=f"/{short_code}",
            total_requests=args.reads,
            concurrency=args.concurrency,
        )
        _print_report("READS (GET /{short_code})", args.reads, read_wall, read_lat, read_statuses)

        write_wall, write_lat, write_statuses = await _run_batch(
            client=client,
            method="POST",
            url="/api/v1/urls",
            total_requests=args.writes,
            concurrency=args.concurrency,
            payload_fn=lambda i: {"long_url": f"https://example.com/item/{i}"},
        )
        _print_report("WRITES (POST /api/v1/urls)", args.writes, write_wall, write_lat, write_statuses)


if __name__ == "__main__":
    asyncio.run(main())
