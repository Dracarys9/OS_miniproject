# Memory Management Simulator (memsim) — Updated README

This is the clean, single-copy README reflecting the latest changes to the project.

## Summary
- Live textual output panel (recent /proc or service lines)
- Per-allocator bar chart and per-component stacked area
- Short-term forecasting (moving average + linear trend)
- CSV logging and headless PNG export for automated demos
- Scenario presets, keyboard shortcuts, and GUI buttons
- Larger, persistent `pulse` command (32 MB)
- Service: `tag=` support for allocations, increased timeouts, and robust write handling

## Quick start (Windows simulator)
1. Create and activate a venv, install `matplotlib`.
2. Start the HTTP simulator: `python memsim_service.py`.
3. Start a workload: `python scripts/memsim_workload.py --duration 60`.
4. Run the visualizer: `python memsim_visualizer.py --duration 0`.

## Headless PNG capture
`python memsim_visualizer.py --headless --duration 30 --save-png memsim_demo.png`

## Hotkeys
- `p` — Pulse (32 MB)
- `i` — Manual command prompt
- `1/2/3` — Scenario presets
- `0` — Stop scenario

## Commands
- `alloc <size> [kmalloc|vmalloc|pages] [tag=<component>]`
- `free <id>`
- `clear`
- `list`

## Files changed / notes
- `memsim_visualizer.py` — new panels, forecasting, CSV, headless PNG, UI controls.
- `memsim_service.py` — `tag=` support, robust write handling.
- `scripts/memsim_workload.py` — tags allocations and longer timeout.

If you want I will replace `README.md` with this clean copy (I can commit the change).  