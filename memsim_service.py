#!/usr/bin/env python3
"""memsim_service.py - user-space simulator for Windows/portable use.

This script implements a lightweight HTTP server that simulates the
`/proc/memsim` interface used in the lab. It maintains an in-memory list
of allocations and supports the following operations via HTTP:

GET  /memsim         -> returns a text blob equivalent to /proc/memsim
POST /memsim         -> accept plain-text body containing a single command

Supported commands (same text as kernel version):
  alloc <size> [kmalloc|vmalloc|pages]
  free <id>
  clear
  list

This allows the existing Python visualiser to poll the service at
http://127.0.0.1:8765/memsim on Windows. It uses only the Python standard
library so no extra packages are required.
"""

from http.server import HTTPServer, BaseHTTPRequestHandler
import threading
import urllib.parse
import json
import time
import re
import sys
import os

PORT = 8765

class MemBlock:
    def __init__(self, id_, size, method, ptr=None, order=0):
        self.id = id_
        self.size = size
        self.method = method
        self.tag = None
        self.ptr = ptr
        self.order = order

    def to_line(self):
        # Format similar to kernel /proc output; include optional tag if present
        tag_field = f" tag={self.tag}" if self.tag else ""
        return f"id={self.id} size={self.size} method={self.method}{tag_field} addr={hex(id(self))}"


class MemSim:
    def __init__(self):
        self.lock = threading.Lock()
        self.blocks = []
        self.next_id = 1

    def parse_size(self, s):
        s = s.strip()
        m = re.match(r"^(\d+)([KkMm])?$", s)
        if not m:
            try:
                return int(s)
            except Exception:
                return 0
        value = int(m.group(1))
        suf = m.group(2)
        if suf and suf.lower() == 'k':
            return value * 1024
        if suf and suf.lower() == 'm':
            return value * 1024 * 1024
        return value

    def add_block(self, size, method):
        with self.lock:
            bid = self.next_id
            self.next_id += 1
            block = MemBlock(bid, size, method)
            self.blocks.append(block)
            return bid

    def remove_block(self, id_):
        with self.lock:
            for b in list(self.blocks):
                if b.id == id_:
                    self.blocks.remove(b)
                    return True
            return False

    def clear(self):
        with self.lock:
            self.blocks.clear()

    def list_lines(self):
        with self.lock:
            lines = [b.to_line() for b in self.blocks]
        total = sum(b.size for b in self.blocks)
        # Simulate system free memory as (we cannot query Windows physical memory here portably)
        free_sim = max(0, 8 * 1024 * 1024 * 1024 - total)  # pretend 8 GiB system
        lines.append(f"total_bytes={total}")
        lines.append(f"system_free={free_sim}")
        return "\n".join(lines) + "\n"


SIM = MemSim()


class Handler(BaseHTTPRequestHandler):
    def _read_body(self):
        length = int(self.headers.get('Content-Length', 0))
        if length:
            return self.rfile.read(length).decode('utf-8')
        return ''

    def do_GET(self):
        if self.path.startswith('/memsim'):
            body = SIM.list_lines()
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Content-Length', str(len(body.encode('utf-8'))))
            self.end_headers()
            try:
                self.wfile.write(body.encode('utf-8'))
            except (BrokenPipeError, ConnectionAbortedError) as e:
                # client disconnected before we could write; log and continue
                print(f"Client disconnected during GET response: {e}")
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path.startswith('/memsim'):
            cmd = self._read_body().strip()
            if not cmd:
                self.send_response(400)
                self.end_headers()
                return
            out = self.process_cmd(cmd)
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Content-Length', str(len(out.encode('utf-8'))))
            self.end_headers()
            try:
                self.wfile.write(out.encode('utf-8'))
            except (BrokenPipeError, ConnectionAbortedError) as e:
                # client likely timed out and closed the socket; ignore
                print(f"Client disconnected during POST response: {e}")
        else:
            self.send_response(404)
            self.end_headers()

    def process_cmd(self, cmd):
        parts = cmd.split()
        if not parts:
            return 'noop\n'
        op = parts[0].lower()
        if op == 'alloc':
            if len(parts) < 2:
                return 'error: alloc needs size\n'
            # allow alloc <size> or alloc file=<path> or alloc <size> tag=... method
            raw_size_token = parts[1]
            method = None
            tag = None
            file_path = None
            # parse remaining tokens: explicit method like 'vmalloc' or key=value pairs like tag=web or file=path
            for tok in parts[2:]:
                if '=' in tok:
                    k, v = tok.split('=', 1)
                    if k == 'tag':
                        tag = v
                    elif k == 'file':
                        # allow URL-encoded paths or plain paths
                        file_path = urllib.parse.unquote(v)
                else:
                    # token without '=' may be an explicit method
                    if tok in ('kmalloc', 'vmalloc', 'pages'):
                        method = tok

            # determine size: from file if provided, otherwise parse token
            if file_path:
                try:
                    if not os.path.exists(file_path) or not os.path.isfile(file_path):
                        return f'error: file not found: {file_path}\n'
                    size = os.path.getsize(file_path)
                except Exception as e:
                    return f'error: cannot read file size: {e}\n'
            else:
                size = SIM.parse_size(raw_size_token)

            if method is None:
                method = ('pages' if size > 2 * 1024 * 1024 else 'vmalloc' if size > 256 * 1024 else 'kmalloc')
            if method not in ('kmalloc', 'vmalloc', 'pages'):
                return f'error: unknown method {method}\n'
            bid = SIM.add_block(size, method)
            # store tag on the newly added block
            if bid and tag:
                with SIM.lock:
                    for b in SIM.blocks:
                        if b.id == bid:
                            b.tag = tag
                            break
            # include file= in response when used
            return f'alloc id={bid} size={size} method={method}' + (f' tag={tag}' if tag else '') + (f' file={file_path}' if file_path else '') + "\n"
        elif op == 'free':
            if len(parts) < 2:
                return 'error: free needs id\n'
            try:
                id_ = int(parts[1])
            except ValueError:
                return 'error: bad id\n'
            ok = SIM.remove_block(id_)
            return (f'freed {id_}\n' if ok else f'error: id {id_} not found\n')
        elif op == 'clear':
            SIM.clear()
            return 'cleared\n'
        elif op == 'list':
            return SIM.list_lines()
        else:
            return 'error: unknown command\n'


def run_server(port=PORT):
    server = HTTPServer(('127.0.0.1', port), Handler)
    print(f"memsim service listening on http://127.0.0.1:{port}/memsim")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()


if __name__ == '__main__':
    run_server()
