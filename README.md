README-CLEAN: Memory Management Simulator (single copy)

This file intentionally contains a single, minimal README copy. If you still see repeated content, please reload the workspace. 

# Memory Management Simulator (memsim)

An educational memory-allocation simulator and visualizer for Operating Systems labs.
This repository contains a tiny kernel-mode example (Linux), a Windows-friendly HTTP
simulator, workload scripts, and a Matplotlib-based visualizer with interactive controls
and headless capture for demos.

## What's new (summary)
- Live textual output panel (recent /proc or service lines)
- Per-allocator bar chart and per-component stacked area
- Short-term forecasting (moving average + linear trend)
- CSV logging and headless PNG export for automated demos
- Scenario presets, keyboard shortcuts, and GUI buttons
- Larger, persistent `pulse` command (32 MB) for clear demo spikes
- Service: `tag=` support for allocations, increased timeouts, and robust write handling

## Project layout
- `memsim_kmod.c` — Linux kernel module (read-only `/proc/memsim`) — Linux only
- `memsim_service.py` — HTTP simulator for Windows and headless runs (http://127.0.0.1:8765/memsim)
- `memsim_visualizer.py` — Matplotlib dashboard (interactive or headless)
- `memsim_client.py` — helper to POST textual commands to the service
- `scripts/memsim_workload.py` — workload generator (tags allocations by component)
- `scripts/memsim_pulse.py` — pulse generator for alloc/free spikes
- `scripts/scenario_runner.py` — orchestrator that can produce headless PNGs

## Dependencies
- Python 3.8+ (3.10/3.11/3.12 tested)
- `matplotlib`

Install (recommended in PowerShell):

```pwsh
python -m venv .venv
& ./.venv/Scripts/Activate.ps1
pip install --upgrade pip
pip install matplotlib
```

## Quick run (Windows / simulator)

1. Start the HTTP simulator:

```pwsh
& ./.venv/Scripts/Activate.ps1
python memsim_service.py
```

2. Start a workload (in another shell):

```pwsh
& ./.venv/Scripts/Activate.ps1
python scripts/memsim_workload.py --duration 60 --intensity 1.25
```

3. Start the visualizer (interactive):

```pwsh
& ./.venv/Scripts/Activate.ps1
python memsim_visualizer.py --duration 0
```

Notes:
- The visualizer auto-detects the HTTP service on Windows and `/proc/memsim` on Linux.
- `--duration 0` runs indefinitely until you close the window.

## Headless / automated demo

Capture a PNG without opening the GUI:

```pwsh
& ./.venv/Scripts/Activate.ps1
python memsim_visualizer.py --headless --duration 30 --save-png memsim_demo.png
```

Or use the orchestrator to start service+workload+headless visualizer:

```pwsh
& ./.venv/Scripts/Activate.ps1
python scripts/scenario_runner.py --duration-sec 15 --intensity 1.5 --out memsim_demo.png
```

## Interactive UI (hotkeys and buttons)
- `p` or `Pulse` button — trigger a 32 MB pulse that persists for a few samples then frees
- `i` — prompt for a manual command (e.g. `alloc 4M vmalloc tag=db`)
- `1`,`2`,`3` or `Scenario 1/2/3` buttons — start preset scenarios
- `0` or `Stop` button — stop a running scenario

Buttons in the GUI perform the same actions as the keys.

## Commands supported (writes)
- `alloc <size> [kmalloc|vmalloc|pages] [tag=<component>]`
- `free <id>`
- `clear`
- `list`

Example (client):

```pwsh
python memsim_client.py "alloc 16M vmalloc tag=cache"
```

Using `tag=` lets the visualizer attribute allocations to logical components (web, cache, analytics) and show stacked area charts by component.

## Developer notes / changed files
- `memsim_visualizer.py`: multi-panel UI, per-method bars, per-component stacked area, recent textual pane, forecasting, CSV logging, headless PNG save, pulse persistence, scenario presets, keyboard shortcuts and buttons.
- `memsim_service.py`: added `tag=` parsing for `alloc` and robust response writes to handle client disconnects.
- `scripts/memsim_workload.py`: now tags allocations and uses a longer HTTP timeout.
- `memsim_client.py`: increased client timeout to 5s.

## Troubleshooting
- No data in visualizer: ensure `memsim_service.py` is running (Windows) or kernel module is loaded (Linux `/proc/memsim`).
- POST timeouts: increase `--timeout` on clients or confirm `127.0.0.1:8765` is reachable.
- Server tracebacks on writes: update includes handling for BrokenPipe/ConnectionAborted; restart the service after pulling updates.

## Running on Linux (optional kernel module)

Building the kernel module requires matching kernel headers and build tools (Linux VM):

```bash
make
sudo insmod memsim_kmod.ko
cat /proc/memsim
echo "alloc 8M vmalloc" | sudo tee /proc/memsim
sudo python3 memsim_visualizer.py
sudo rmmod memsim_kmod
```

If kernel headers are missing, install them for your distribution (e.g., `linux-headers-$(uname -r)` on Debian/Ubuntu).

## Next steps (ideas)
- Replace linear forecast with a small ARIMA/Prophet model (requires `statsmodels` or `prophet`).
- Add a Plotly Dash web UI for remote demos.

If you'd like, I can add a `requirements.txt` and commit the README changes.

---
*Updated: November 17, 2025*

# Memory Management Simulator (memsim)

A compact teaching project for FR. CRCE Operating Systems Lab 2025-26. The kernel component allocates/free memory using three allocators and reports through `/proc/memsim`; the Python script plots two live lines so you can see the effect from user space.

## Team division (three students)
- **Student A** – `/proc` file creation and `memsim_write` command parser (both kernel + reader loop in Python).
- **Student B** – allocation bookkeeping list, size parsing, and memory helpers in the kernel; history buffers in Python.
- **Student C** – reporting to `/proc`, module init/exit cleanup, and the matplotlib animation loop.

## Files
- `memsim_kmod.c` – short Linux kernel module (kmalloc, vmalloc, pages in ~150 lines).
- `Makefile` – minimal Kbuild wrapper.
- `memsim_visualizer.py` – matplotlib monitor with live text overlay + optional CSV logging.

## Requirements (run on a Ubuntu/Linux VM)
- `sudo apt install build-essential linux-headers-$(uname -r)`
- `sudo apt install python3 python3-pip && pip3 install matplotlib`
- Root shell for `insmod`, `tee /proc/memsim`, and running the visualizer.

> **Windows note:** this VS Code workspace is on Windows, so you cannot build or load the module here. Copy the folder to a Linux machine/VM before running the steps below.

## Running natively on Windows (no kernel module)

The project includes a Windows-friendly simulator so you can run the whole demo
without building a kernel module. It uses a small HTTP service and the existing
visualiser.

Steps:

1. Install Python 3 on Windows and ensure `python` is on your PATH.
2. From the project folder run the service: `python memsim_service.py` (or use
   `run_memsim_windows.cmd` to start it and the visualiser). The service listens
   on http://127.0.0.1:8765/memsim.
2. You can interact by hand with `python memsim_client.py "alloc 2M"` or use one
   # Memory Management Simulator (memsim)

   An educational memory-allocation simulator and visualizer for Operating Systems labs.
   This repository contains a tiny kernel-mode example (Linux), a Windows-friendly HTTP
   simulator, workload scripts, and a Matplotlib-based visualizer with interactive controls
   and headless capture for demos.

   **This README has been updated to reflect recent enhancements:**
   - Live textual output panel (recent lines)
   - Per-allocator bar chart and per-component stacked area
   - Simple short-term forecasting (moving average + linear trend)
   - CSV logging and headless PNG export for automated demos
   - Scenario presets, keyboard shortcuts, and GUI buttons
   - Larger, persistent "pulse" command for visible demonstration spikes
   - Server improvements: allocation `tag=` support, increased client timeouts,
      and robust handling of client disconnects

   **Project layout**
   - `memsim_kmod.c` — Linux kernel module (read-only `/proc/memsim`) — for Linux only.
   - `memsim_service.py` — HTTP simulator for Windows and headless runs (listens on port 8765).
   - `memsim_visualizer.py` — Matplotlib dashboard (interactive or headless). Main demo UI.
   - `memsim_client.py` — small helper to POST commands to the service.
   - `scripts/memsim_workload.py` — workload generator (now tags allocations with components).
   - `scripts/memsim_pulse.py` — pulse generator for repeated alloc/free spikes.
   - `scripts/scenario_runner.py` — orchestrates service + workload + visualizer and can produce PNGs.

   **Dependencies**
   - Python 3.8+ (3.10/3.11/3.12 tested)
   - `matplotlib` (for the visualizer)
   - (Linux only) kernel headers and build tools to compile the `memsim_kmod.c` sample module

   Install Python deps (recommended in a venv):

   ```pwsh
   python -m venv .venv
   & ./.venv/Scripts/Activate.ps1
   pip install --upgrade pip
   pip install matplotlib
   ```

   **Quick run (Windows / no kernel module)**

   1. Start the simulator service (listens on http://127.0.0.1:8765/memsim):

   ```pwsh
   & ./.venv/Scripts/Activate.ps1
   python memsim_service.py
   ```

   2. In another shell, start a workload (tags allocations by component for the visualizer):

   ```pwsh
   & ./.venv/Scripts/Activate.ps1
   python scripts/memsim_workload.py --duration 60 --intensity 1.25
   ```

   3. Start the visualizer (interactive):

   ```pwsh
   & ./.venv/Scripts/Activate.ps1
   python memsim_visualizer.py --duration 0
   ```

   Notes:
   - `--duration 0` (or omit) keeps the visualizer running indefinitely until you close it.
   - The visualizer auto-detects the HTTP simulator on Windows and `/proc/memsim` on Linux.

   **Headless mode / automated demo**

   Use the visualizer in headless mode to capture a PNG after N samples. Useful for CI, slides, or quick scripted demos:

   ```pwsh
   & ./.venv/Scripts/Activate.ps1
   python memsim_visualizer.py --headless --duration 30 --save-png memsim_demo.png
   ```

   Or use the orchestration helper (starts service + workload + headless visualizer and saves PNG):

   ```pwsh
   & ./.venv/Scripts/Activate.ps1
   python scripts/scenario_runner.py --duration-sec 15 --intensity 1.5 --out memsim_demo.png
   ```

   **Interactive UI: hotkeys & buttons**
   - `p` key or `Pulse` button: trigger a large (32 MB) demonstrative allocation that persists for a few samples then frees automatically.
   - `i` key: open a prompt to send a manual command to the service (e.g., `alloc 4M vmalloc tag=db`).
   - `1`, `2`, `3` keys or `Scenario 1/2/3` buttons: launch configured scenario presets (see `scripts/`).
   - `0` key or `Stop` button: stop a running scenario.
   - The GUI also provides click-able `Pulse`, `Scenario 1`, `Scenario 2`, `Scenario 3`, and `Stop` buttons.

   **Supported write commands (same as before, plus optional tag)**
   - `alloc <size> [kmalloc|vmalloc|pages] [tag=<component>]`
   - `free <id>`
   - `clear`
   - `list`

   Example with tag:
   ```pwsh
   python memsim_client.py "alloc 16M vmalloc tag=cache"
   ```

   The `tag=` field allows the visualizer to attribute allocations to logical components (web, cache, analytics, etc.) and render a per-component stacked area.

   **What changed (developer notes)**
   - `memsim_visualizer.py`
      - Refactored to multiple panels: totals time-series, per-allocator bar chart, per-component stacked area, recent text/log pane, and control buttons.
      - Added simple forecasting (moving average + linear trend) and threshold-based alert bands.
      - Added keyboard shortcuts and GUI buttons; headless PNG export and CSV logging.
      - Pulse behavior increased to 32 MB and persists a few samples to be visually noticeable.

   - `memsim_service.py`
      - Accepts `tag=<component>` on `alloc` commands and exposes tags in the textual output.
      - Response writes are wrapped to handle client disconnects gracefully (avoid server crashes on BrokenPipe).

   - `scripts/memsim_workload.py`
      - Now tags allocations (`tag=`) so the visualizer can aggregate by component.
      - Increased HTTP client timeout to be more robust with slower demos.

   - `memsim_client.py`
      - Increased client timeout to 5s to avoid transient failures during demonstrations.

   **Troubleshooting**
   - If the visualizer shows no data: ensure `memsim_service.py` is running (Windows) or `/proc/memsim` is present (Linux kernel module loaded).
   - If POST commands time out: increase `--timeout` or confirm the service is reachable at `127.0.0.1:8765`.
   - If you saw server tracebacks earlier: update includes robust handling for client disconnects; restart the service after applying changes.

   **Running on Linux (optional kernel module)**
   The kernel module is a compact example and requires kernel headers and root. Typical flow (on a Linux VM):
# Memory Management Simulator (memsim)

An educational memory-allocation simulator and visualizer for Operating Systems labs.
This repository contains a tiny kernel-mode example (Linux), a Windows-friendly HTTP
simulator, workload scripts, and a Matplotlib-based visualizer with interactive controls
and headless capture for demos.

**This README has been updated to reflect recent enhancements:**
- Live textual output panel (recent lines)
- Per-allocator bar chart and per-component stacked area
- Simple short-term forecasting (moving average + linear trend)
- CSV logging and headless PNG export for automated demos
- Scenario presets, keyboard shortcuts, and GUI buttons
- Larger, persistent "pulse" command for visible demonstration spikes
- Server improvements: allocation `tag=` support, increased client timeouts,
   and robust handling of client disconnects

**Project layout**
- `memsim_kmod.c` — Linux kernel module (read-only `/proc/memsim`) — for Linux only.
- `memsim_service.py` — HTTP simulator for Windows and headless runs (listens on port 8765).
- `memsim_visualizer.py` — Matplotlib dashboard (interactive or headless). Main demo UI.
- `memsim_client.py` — small helper to POST commands to the service.
- `scripts/memsim_workload.py` — workload generator (now tags allocations with components).
- `scripts/memsim_pulse.py` — pulse generator for repeated alloc/free spikes.
- `scripts/scenario_runner.py` — orchestrates service + workload + visualizer and can produce PNGs.

**Dependencies**
- Python 3.8+ (3.10/3.11/3.12 tested)
- `matplotlib` (for the visualizer)
- (Linux only) kernel headers and build tools to compile the `memsim_kmod.c` sample module

Install Python deps (recommended in a venv):

```pwsh
python -m venv .venv
& ./.venv/Scripts/Activate.ps1
pip install --upgrade pip
pip install matplotlib
```

**Quick run (Windows / no kernel module)**

1. Start the simulator service (listens on http://127.0.0.1:8765/memsim):

```pwsh
& ./.venv/Scripts/Activate.ps1
python memsim_service.py
```

2. In another shell, start a workload (tags allocations by component for the visualizer):

```pwsh
& ./.venv/Scripts/Activate.ps1
python scripts/memsim_workload.py --duration 60 --intensity 1.25
```

3. Start the visualizer (interactive):

```pwsh
& ./.venv/Scripts/Activate.ps1
python memsim_visualizer.py --duration 0
```

Notes:
- `--duration 0` (or omit) keeps the visualizer running indefinitely until you close it.
- The visualizer auto-detects the HTTP simulator on Windows and `/proc/memsim` on Linux.

**Headless mode / automated demo**

Use the visualizer in headless mode to capture a PNG after N samples. Useful for CI, slides, or quick scripted demos:

```pwsh
& ./.venv/Scripts/Activate.ps1
python memsim_visualizer.py --headless --duration 30 --save-png memsim_demo.png
```

Or use the orchestration helper (starts service + workload + headless visualizer and saves PNG):

```pwsh
& ./.venv/Scripts/Activate.ps1
python scripts/scenario_runner.py --duration-sec 15 --intensity 1.5 --out memsim_demo.png
```

**Interactive UI: hotkeys & buttons**
- `p` key or `Pulse` button: trigger a large (32 MB) demonstrative allocation that persists for a few samples then frees automatically.
- `i` key: open a prompt to send a manual command to the service (e.g., `alloc 4M vmalloc tag=db`).
- `1`, `2`, `3` keys or `Scenario 1/2/3` buttons: launch configured scenario presets (see `scripts/`).
- `0` key or `Stop` button: stop a running scenario.
- The GUI also provides click-able `Pulse`, `Scenario 1`, `Scenario 2`, `Scenario 3`, and `Stop` buttons.

**Supported write commands (same as before, plus optional tag)**
- `alloc <size> [kmalloc|vmalloc|pages] [tag=<component>]`
- `free <id>`
- `clear`
- `list`

Example with tag:
```pwsh
python memsim_client.py "alloc 16M vmalloc tag=cache"
```

The `tag=` field allows the visualizer to attribute allocations to logical components (web, cache, analytics, etc.) and render a per-component stacked area.

**What changed (developer notes)**
- `memsim_visualizer.py`
   - Refactored to multiple panels: totals time-series, per-allocator bar chart, per-component stacked area, recent text/log pane, and control buttons.
   - Added simple forecasting (moving average + linear trend) and threshold-based alert bands.
   - Added keyboard shortcuts and GUI buttons; headless PNG export and CSV logging.
   - Pulse behavior increased to 32 MB and persists a few samples to be visually noticeable.

- `memsim_service.py`
   - Accepts `tag=<component>` on `alloc` commands and exposes tags in the textual output.
   - Response writes are wrapped to handle client disconnects gracefully (avoid server crashes on BrokenPipe).

- `scripts/memsim_workload.py`
   - Now tags allocations (`tag=`) so the visualizer can aggregate by component.
   - Increased HTTP client timeout to be more robust with slower demos.

- `memsim_client.py`
   - Increased client timeout to 5s to avoid transient failures during demonstrations.

**Troubleshooting**
- If the visualizer shows no data: ensure `memsim_service.py` is running (Windows) or `/proc/memsim` is present (Linux kernel module loaded).
- If POST commands time out: increase `--timeout` or confirm the service is reachable at `127.0.0.1:8765`.
- If you saw server tracebacks earlier: update includes robust handling for client disconnects; restart the service after applying changes.

**Running on Linux (optional kernel module)**
The kernel module is a compact example and requires kernel headers and root. Typical flow (on a Linux VM):
# Memory Management Simulator (memsim)

An educational memory-allocation simulator and visualizer for Operating Systems labs.
This repository contains a tiny kernel-mode example (Linux), a Windows-friendly HTTP
simulator, workload scripts, and a Matplotlib-based visualizer with interactive controls
and headless capture for demos.

**This README has been updated to reflect recent enhancements:**
- Live textual output panel (recent lines)
- Per-allocator bar chart and per-component stacked area
- Simple short-term forecasting (moving average + linear trend)
- CSV logging and headless PNG export for automated demos
- Scenario presets, keyboard shortcuts, and GUI buttons
- Larger, persistent "pulse" command for visible demonstration spikes
- Server improvements: allocation `tag=` support, increased client timeouts,
   and robust handling of client disconnects

**Project layout**
- `memsim_kmod.c` — Linux kernel module (read-only `/proc/memsim`) — for Linux only.
- `memsim_service.py` — HTTP simulator for Windows and headless runs (listens on port 8765).
- `memsim_visualizer.py` — Matplotlib dashboard (interactive or headless). Main demo UI.
- `memsim_client.py` — small helper to POST commands to the service.
- `scripts/memsim_workload.py` — workload generator (now tags allocations with components).
- `scripts/memsim_pulse.py` — pulse generator for repeated alloc/free spikes.
- `scripts/scenario_runner.py` — orchestrates service + workload + visualizer and can produce PNGs.

**Dependencies**
- Python 3.8+ (3.10/3.11/3.12 tested)
- `matplotlib` (for the visualizer)
- (Linux only) kernel headers and build tools to compile the `memsim_kmod.c` sample module

Install Python deps (recommended in a venv):

```pwsh
python -m venv .venv
& ./.venv/Scripts/Activate.ps1
pip install --upgrade pip
pip install matplotlib
```

**Quick run (Windows / no kernel module)**

1. Start the simulator service (listens on http://127.0.0.1:8765/memsim):

```pwsh
& ./.venv/Scripts/Activate.ps1
python memsim_service.py
```

2. In another shell, start a workload (tags allocations by component for the visualizer):

```pwsh
& ./.venv/Scripts/Activate.ps1
python scripts/memsim_workload.py --duration 60 --intensity 1.25
```

3. Start the visualizer (interactive):

```pwsh
& ./.venv/Scripts/Activate.ps1
python memsim_visualizer.py --duration 0
```

Notes:
- `--duration 0` (or omit) keeps the visualizer running indefinitely until you close it.
- The visualizer auto-detects the HTTP simulator on Windows and `/proc/memsim` on Linux.

**Headless mode / automated demo**

Use the visualizer in headless mode to capture a PNG after N samples. Useful for CI, slides, or quick scripted demos:

```pwsh
& ./.venv/Scripts/Activate.ps1
python memsim_visualizer.py --headless --duration 30 --save-png memsim_demo.png
```

Or use the orchestration helper (starts service + workload + headless visualizer and saves PNG):

```pwsh
& ./.venv/Scripts/Activate.ps1
python scripts/scenario_runner.py --duration-sec 15 --intensity 1.5 --out memsim_demo.png
```

**Interactive UI: hotkeys & buttons**
- `p` key or `Pulse` button: trigger a large (32 MB) demonstrative allocation that persists for a few samples then frees automatically.
- `i` key: open a prompt to send a manual command to the service (e.g., `alloc 4M vmalloc tag=db`).
- `1`, `2`, `3` keys or `Scenario 1/2/3` buttons: launch configured scenario presets (see `scripts/`).
- `0` key or `Stop` button: stop a running scenario.
- The GUI also provides click-able `Pulse`, `Scenario 1`, `Scenario 2`, `Scenario 3`, and `Stop` buttons.

**Supported write commands (same as before, plus optional tag)**
- `alloc <size> [kmalloc|vmalloc|pages] [tag=<component>]`
- `free <id>`
- `clear`
- `list`

Example with tag:
```pwsh
python memsim_client.py "alloc 16M vmalloc tag=cache"
```

The `tag=` field allows the visualizer to attribute allocations to logical components (web, cache, analytics, etc.) and render a per-component stacked area.

**What changed (developer notes)**
- `memsim_visualizer.py`
   - Refactored to multiple panels: totals time-series, per-allocator bar chart, per-component stacked area, recent text/log pane, and control buttons.
   - Added simple forecasting (moving average + linear trend) and threshold-based alert bands.
   - Added keyboard shortcuts and GUI buttons; headless PNG export and CSV logging.
   - Pulse behavior increased to 32 MB and persists a few samples to be visually noticeable.

- `memsim_service.py`
   - Accepts `tag=<component>` on `alloc` commands and exposes tags in the textual output.
   - Response writes are wrapped to handle client disconnects gracefully (avoid server crashes on BrokenPipe).

- `scripts/memsim_workload.py`
   - Now tags allocations (`tag=`) so the visualizer can aggregate by component.
   - Increased HTTP client timeout to be more robust with slower demos.

- `memsim_client.py`
   - Increased client timeout to 5s to avoid transient failures during demonstrations.

**Troubleshooting**
- If the visualizer shows no data: ensure `memsim_service.py` is running (Windows) or `/proc/memsim` is present (Linux kernel module loaded).
- If POST commands time out: increase `--timeout` or confirm the service is reachable at `127.0.0.1:8765`.
- If you saw server tracebacks earlier: update includes robust handling for client disconnects; restart the service after applying changes.

**Running on Linux (optional kernel module)**
The kernel module is a compact example and requires kernel headers and root. Typical flow (on a Linux VM):

```bash
make
sudo insmod memsim_kmod.ko
cat /proc/memsim
# test writes
echo "alloc 8M vmalloc" | sudo tee /proc/memsim
sudo python3 memsim_visualizer.py
sudo rmmod memsim_kmod
```

Note: compiling a kernel module requires matching kernel headers and build environment. The Windows simulator is provided so demonstrations do not require this step.

**Next steps / enhancement ideas**
- Replace the simple linear forecast with a small ARIMA or Prophet model for longer-term prediction (would add `statsmodels` or `prophet`).
- Add a lightweight web dashboard (Plotly Dash / FastAPI) for richer interactivity on mobile devices.

If you want, I can:
- add a short `requirements.txt` and `python -m pip install -r requirements.txt` instructions, or
- commit the README update and create a demo script that captures a set of PNGs for a presentation.

---
*Updated: November 17, 2025 — README refreshed to document recent visualizer, service, and script improvements.*
