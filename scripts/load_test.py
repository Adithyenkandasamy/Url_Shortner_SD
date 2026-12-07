"""Async load test script for measuring read (redirect) and write (create URL) throughput."""

import argparse
import asyncio
import random
import statistics
import time
from collections import Counter

import httpx

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 Safari/605.1.15",
]

REFERERS = [
    "https://google.com",
    "https://linkedin.com/feed",
    "https://twitter.com",
    "",
]


async def _run_batch(
    client: httpx.AsyncClient,
    method: str,
    url_fn,
    total_requests: int,
    concurrency: int,
    payload_fn=None,
    headers_fn=None,
) -> tuple[float, list[float], Counter]:
    semaphore = asyncio.Semaphore(concurrency)
    latencies_ms: list[float] = []
    statuses: Counter = Counter()

    async def one_request(idx: int) -> None:
        async with semaphore:
            start = time.perf_counter()
            try:
                url = url_fn(idx) if callable(url_fn) else url_fn
                headers = headers_fn(idx) if headers_fn else None
                if method == "POST":
                    resp = await client.post(url, json=payload_fn(idx), headers=headers)
                else:
                    resp = await client.get(url, headers=headers, follow_redirects=False)
                statuses[resp.status_code] += 1
            except Exception as exc:
                statuses[f"error:{type(exc).__name__}"] += 1
            finally:
                latencies_ms.append((time.perf_counter() - start) * 1000.0)

    wall_start = time.perf_counter()
    await asyncio.gather(*(one_request(i) for i in range(total_requests)))
    wall_seconds = time.perf_counter() - wall_start
    return wall_seconds, latencies_ms, statuses


async def _run_realistic(
    client: httpx.AsyncClient,
    total_requests: int,
    concurrency: int,
    seed_min: int,
    seeded_max: int,
    write_ratio: float,
    cold_only: bool = False,
) -> tuple[float, list[float], Counter, Counter]:
    """Simulate real users: weighted mix of reads across seeded/hot codes and writes."""
    semaphore = asyncio.Semaphore(concurrency)
    latencies_ms: list[float] = []
    read_statuses: Counter = Counter()
    write_statuses: Counter = Counter()
    hot_upper = min(seed_min + 999, seeded_max)

    async def one_user_action(idx: int) -> None:
        async with semaphore:
            is_write = random.random() < write_ratio
            start = time.perf_counter()
            try:
                if is_write:
                    resp = await client.post(
                        "/api/v1/urls",
                        json={"long_url": f"https://example.com/user-created/{idx}"},
                    )
                    write_statuses[resp.status_code] += 1
                else:
                    # 80/20 hot-vs-cold unless --cold forces uniform misses across [seed_min, seeded_max]
                    if not cold_only and random.random() < 0.8:
                        row_id = random.randint(seed_min, hot_upper)
                    else:
                        row_id = random.randint(seed_min, seeded_max)
                    code = f"s{row_id:06x}"
                    headers = {"User-Agent": random.choice(USER_AGENTS)}
                    ref = random.choice(REFERERS)
                    if ref:
                        headers["Referer"] = ref
                    resp = await client.get(f"/{code}", headers=headers, follow_redirects=False)
                    read_statuses[resp.status_code] += 1
            except Exception as exc:
                target = write_statuses if is_write else read_statuses
                target[f"error:{type(exc).__name__}"] += 1
            finally:
                latencies_ms.append((time.perf_counter() - start) * 1000.0)

    wall_start = time.perf_counter()
    await asyncio.gather(*(one_user_action(i) for i in range(total_requests)))
    wall_seconds = time.perf_counter() - wall_start
    return wall_seconds, latencies_ms, read_statuses, write_statuses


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
    parser.add_argument(
        "--realistic",
        action="store_true",
        help="Simulate mixed 90%% reads (80/20 hot/cold across --seeded-max) and 10%% writes",
    )
    parser.add_argument("--seed-min", type=int, default=1, help="Seeded short code range start (default: 1)")
    parser.add_argument("--seeded-max", type=int, default=10_000_000, help="Seeded short code range end (1..N)")
    parser.add_argument("--write-ratio", type=float, default=0.10, help="Write ratio in --realistic mode")
    parser.add_argument("--cold", action="store_true", help="Uniform random reads across [seed_min, seeded_max] (maximize cache misses)")
    args = parser.parse_args()

    limits = httpx.Limits(max_connections=args.concurrency, max_keepalive_connections=args.concurrency)
    async with httpx.AsyncClient(base_url=args.base_url, limits=limits, timeout=10.0) as client:
        if args.realistic:
            total = args.reads + args.writes
            wall, lats, r_stat, w_stat = await _run_realistic(
                client=client,
                total_requests=total,
                concurrency=args.concurrency,
                seed_min=args.seed_min,
                seeded_max=args.seeded_max,
                write_ratio=args.write_ratio,
                cold_only=args.cold,
            )
            combined = r_stat + w_stat
            _print_report("REALISTIC MIXED TRAFFIC (80/20 hot-cold reads + writes)", total, wall, lats, combined)
            print(f"Read statuses  : {dict(r_stat)}")
            print(f"Write statuses : {dict(w_stat)}")
            return

        # Seed one short URL for the isolated read benchmark
        seed = await client.post("/api/v1/urls", json={"long_url": "https://example.com/perf-target"})
        seed.raise_for_status()
        short_code = seed.json()["data"]["short_code"]

        read_wall, read_lat, read_statuses = await _run_batch(
            client=client,
            method="GET",
            url_fn=f"/{short_code}",
            total_requests=args.reads,
            concurrency=args.concurrency,
        )
        _print_report("READS (GET /{short_code})", args.reads, read_wall, read_lat, read_statuses)

        write_wall, write_lat, write_statuses = await _run_batch(
            client=client,
            method="POST",
            url_fn="/api/v1/urls",
            total_requests=args.writes,
            concurrency=args.concurrency,
            payload_fn=lambda i: {"long_url": f"https://example.com/item/{i}"},
        )
        _print_report("WRITES (POST /api/v1/urls)", args.writes, write_wall, write_lat, write_statuses)


if __name__ == "__main__":
    asyncio.run(main())
