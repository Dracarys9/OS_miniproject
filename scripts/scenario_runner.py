#!/usr/bin/env python3
"""Scenario runner: orchestrate service, workload and visualizer then save PNG.

This helper starts the memsim_service, waits for it to become available,
spawns a realistic workload, launches the visualizer (which will auto-exit
after the requested number of samples), waits for the visualizer to finish,
then cleans up the other processes and reports the saved PNG path.

Usage (from project root, venv active):
  python scripts/scenario_runner.py --duration-sec 300 --out slides/demo.png

"""

import argparse
import subprocess
import sys
import time
import urllib.request
import urllib.error
import os

URL = "http://127.0.0.1:8765/memsim"


def wait_for_service(url: str, timeout: float = 10.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.2)
    return False


def start_process(cmd, stdout=None, stderr=None):
    print("Starting:", " ".join(cmd))
    return subprocess.Popen(cmd, stdout=stdout or subprocess.PIPE, stderr=stderr or subprocess.PIPE)


def main():
    parser = argparse.ArgumentParser(description="Run scripted  demo and capture PNG")
    parser.add_argument("--duration-sec", type=int, default=300, help="total demo runtime in seconds")
    parser.add_argument("--intensity", type=float, default=1.5, help="workload intensity for memsim_workload")
    parser.add_argument("--out", default="memsim_demo.png", help="output PNG path")
    parser.add_argument("--poll-interval", type=float, default=1.0, help="visualizer sample interval in seconds")
    args = parser.parse_args()

    project_root = os.path.dirname(os.path.dirname(__file__)) if __file__ else os.getcwd()
    python = sys.executable

    # Start the service
    svc = start_process([python, os.path.join(project_root, 'memsim_service.py')])

    try:
        print("Waiting for service...")
        if not wait_for_service(URL, timeout=15.0):
            print("Service did not respond in time; aborting.")
            svc.terminate()
            return 1

        # Start workload; let it run for the duration
        workload = start_process([python, os.path.join(project_root, 'scripts', 'memsim_workload.py'), '--intensity', str(args.intensity), '--interval', '1.0', '--duration', str(args.duration_sec)])

        # Launch visualizer: it expects duration in samples (1 sample/second)
        samples = max(1, args.duration_sec)
        vis_cmd = [python, os.path.join(project_root, 'memsim_visualizer.py'), '--duration', str(samples), '--save-png', os.path.join(project_root, args.out), '--headless']
        vis = start_process(vis_cmd)

        # Wait for visualizer to complete
        print("Visualizer running; waiting for completion...")
        vis.wait()
        print("Visualizer exited")

    finally:
        for p in (workload, svc):
            try:
                if p and p.poll() is None:
                    print("Terminating", p.args)
                    p.terminate()
                    time.sleep(0.5)
                    if p.poll() is None:
                        p.kill()
            except Exception:
                pass

    if os.path.exists(os.path.join(project_root, args.out)):
        print(f"Demo complete. PNG saved to {os.path.join(project_root, args.out)}")
        return 0
    else:
        print("Demo complete but PNG not found.")
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
