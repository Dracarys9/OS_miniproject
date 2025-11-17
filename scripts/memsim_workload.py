#!/usr/bin/env python3
"""Simulate a multi-tier service that drives memsim for realistic demos."""

import argparse
import math
import random
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

DEFAULT_URL = "http://127.0.0.1:8765/memsim"


@dataclass
class ActiveAlloc:
    alloc_id: int
    component: str
    release: float


def post(url: str, body: str) -> str:
    data = body.encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=5.0) as resp:
        return resp.read().decode("utf-8")


def sample_poisson(lmbda: float) -> int:
    if lmbda <= 0:
        return 0
    limit = math.exp(-lmbda)
    prod = 1.0
    k = 0
    while prod > limit:
        k += 1
        prod *= random.random()
    return k - 1


def parse_alloc_id(reply: str) -> int:
    try:
        return int(reply.split("id=")[1].split()[0])
    except Exception:
        return 0


def choose_method(size: int, preferred: str) -> str:
    if preferred:
        return preferred
    if size > 2 * 1024 * 1024:
        return "pages"
    if size > 256 * 1024:
        return "vmalloc"
    return "kmalloc"


WorkloadSpec = Dict[str, Tuple[int, int, float, float, str, float]]


def default_workloads() -> WorkloadSpec:
    return {
        "web_frontend": (
            64 * 1024,
            512 * 1024,
            1.0,
            3.0,
            "kmalloc",
            4.0,
        ),
        "cache_layer": (
            4 * 1024 * 1024,
            24 * 1024 * 1024,
            20.0,
            60.0,
            "vmalloc",
            0.6,
        ),
        "analytics_job": (
            32 * 1024 * 1024,
            96 * 1024 * 1024,
            45.0,
            90.0,
            "pages",
            0.3,
        ),
    }


def schedule_operations(spec: WorkloadSpec, intensity: float) -> Iterable[Tuple[str, int, float, str]]:
    now = time.monotonic()
    for component, values in spec.items():
        size_min, size_max, hold_min, hold_max, preferred, base_lambda = values
        count = sample_poisson(base_lambda * intensity)
        for _ in range(count):
            size = random.randint(size_min, size_max)
            lifespan = random.uniform(hold_min, hold_max)
            method = choose_method(size, preferred)
            yield component, size, now + lifespan, method


def free_expired(url: str, active: List[ActiveAlloc], now: float) -> None:
    still_live: List[ActiveAlloc] = []
    for entry in active:
        if entry.release <= now:
            try:
                reply = post(url, f"free {entry.alloc_id}")
                print(f"[{entry.component}] {reply.strip()}")
            except urllib.error.URLError as err:
                print(f"free error: {err}")
                still_live.append(entry)
        else:
            still_live.append(entry)
    active[:] = still_live


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a realistic workload against memsim service")
    parser.add_argument("--url", default=DEFAULT_URL, help="memsim service endpoint")
    parser.add_argument("--intensity", type=float, default=1.0, help="scale workload up or down")
    parser.add_argument("--interval", type=float, default=1.0, help="seconds between scheduling rounds")
    parser.add_argument("--duration", type=float, default=0.0, help="total runtime in seconds (0 = until Ctrl+C)")
    parser.add_argument("--seed", type=int, help="random seed for reproducible runs")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    workloads = default_workloads()
    active: List[ActiveAlloc] = []
    end_time = time.monotonic() + args.duration if args.duration > 0 else None

    try:
        while True:
            now = time.monotonic()
            if end_time and now >= end_time:
                break

            free_expired(args.url, active, now)

            for component, size, release_time, method in schedule_operations(workloads, args.intensity):
                try:
                    # include component tag so visualiser can attribute allocations
                    reply = post(args.url, f"alloc {size} {method} tag={component}")
                    alloc_id = parse_alloc_id(reply)
                    if alloc_id:
                        active.append(ActiveAlloc(alloc_id, component, release_time))
                        print(f"[{component}] {reply.strip()} (holds {release_time - now:.1f}s)")
                    else:
                        print(f"[{component}] allocation failed: {reply.strip()}")
                except urllib.error.URLError as err:
                    print(f"alloc error for {component}: {err}")

            time.sleep(max(0.1, args.interval))
    except KeyboardInterrupt:
        pass

    print("Draining remaining allocations...")
    now = time.monotonic()
    free_expired(args.url, active, now + 10_000)
    try:
        print(post(args.url, "clear").strip())
    except urllib.error.URLError:
        pass


if __name__ == "__main__":
    main()
