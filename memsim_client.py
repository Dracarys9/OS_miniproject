#!/usr/bin/env python3
"""Simple client to send commands to memsim_service on localhost.

Usage examples (Windows/CMD/PowerShell):
  python memsim_client.py "alloc 2M"
  python memsim_client.py "free 1"
  python memsim_client.py "list"

This script uses only the Python standard library so it will run on Windows
without extra packages.
"""

import sys
import urllib.request
import urllib.error

URL = "http://127.0.0.1:8765/memsim"


def send(cmd):
    data = cmd.encode('utf-8')
    req = urllib.request.Request(URL, data=data, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            print(resp.read().decode('utf-8'), end='')
    except urllib.error.URLError as e:
        print(f"Failed to contact memsim service at {URL}: {e}")


def main():
    if len(sys.argv) < 2:
        print("Usage: memsim_client.py \"<command>\"")
        print("Examples: \"alloc 2M\", \"free 1\", \"list\"")
        return
    cmd = ' '.join(sys.argv[1:])
    send(cmd)


if __name__ == '__main__':
    main()
