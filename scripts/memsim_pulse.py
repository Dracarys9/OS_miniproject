#!/usr/bin/env python3
"""Drive memsim_service with random alloc/free cycles for live demos."""

import argparse
import random
import time
import urllib.error
import urllib.request

DEFAULT_URL = "http://127.0.0.1:8765/memsim"


def post(url: str, body: str) -> str:
    data = body.encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=2.0) as resp:
        return resp.read().decode("utf-8")


def choose_size(min_k: int, max_k: int) -> int:
    return random.randint(min_k, max_k) * 1024


def main() -> None:
    parser = argparse.ArgumentParser(description="Continuously exercise memsim service")
    parser.add_argument("--url", default=DEFAULT_URL, help="service endpoint to target")
    parser.add_argument("--min-k", type=int, default=1024, help="minimum allocation size in KiB")
    parser.add_argument("--max-k", type=int, default=12288, help="maximum allocation size in KiB")
    parser.add_argument("--interval", type=float, default=1.5, help="delay between operations in seconds")
    parser.add_argument("--duration", type=int, default=0, help="number of operations to perform (0 = infinite)")
    parser.add_argument("--seed", type=int, help="random seed for reproducibility")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    active_ids = []
    count = 0

    try:
        while True:
            if args.duration and count >= args.duration:
                break

            do_alloc = not active_ids or random.random() < 0.65
            try:
                if do_alloc:
                    size_bytes = choose_size(args.min_k, args.max_k)
                    method = "pages" if size_bytes > 2 * 1024 * 1024 else "vmalloc" if size_bytes > 256 * 1024 else "kmalloc"
                    reply = post(args.url, f"alloc {size_bytes} {method}")
                    print(reply.strip())
                    if "id=" in reply:
                        try:
                            new_id = int(reply.split("id=")[1].split()[0])
                            active_ids.append(new_id)
                        except Exception:
                            pass
                else:
                    vid = random.choice(active_ids)
                    reply = post(args.url, f"free {vid}")
                    print(reply.strip())
                    if reply.startswith("freed"):
                        active_ids.remove(vid)
            except urllib.error.URLError as err:
                print(f"connection error: {err}")
                time.sleep(2.0)
                continue

            count += 1
            time.sleep(max(0.1, args.interval))
    except KeyboardInterrupt:
        pass

    if active_ids:
        try:
            print(post(args.url, "clear").strip())
        except urllib.error.URLError:
            pass


if __name__ == "__main__":
    main()
