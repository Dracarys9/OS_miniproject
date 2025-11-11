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

## Quick start (on Linux)
```bash
sudo make
sudo insmod memsim_kmod.ko
cat /proc/memsim

echo "alloc 8M vmalloc" | sudo tee /proc/memsim
echo "alloc 1M" | sudo tee /proc/memsim     # default allocator auto-selected
echo "free 1" | sudo tee /proc/memsim
cat /proc/memsim

sudo python3 memsim_visualizer.py
# extra: log to CSV for later screenshots
sudo python3 memsim_visualizer.py --log-file memsim_log.csv --duration 60

sudo rmmod memsim_kmod
```

### Supported commands (write to `/proc/memsim`)
- `alloc <size> [kmalloc|vmalloc|pages]`
- `free <id>`
- `clear`
- `list` (same as reading the file)

Sizes accept suffixes: `32K`, `4M`, `4096`.

## Post-lab answers
1. **Why `__get_free_pages()`?** To grab physically contiguous pages from the buddy allocator for larger allocations.
2. **Why unload carefully?** Kernel modules run with full privileges; leaking memory or pointers can destabilise the system, so cleanup is mandatory.
3. **How does `/proc` help?** It exposes kernel state as a simple file interface, so user programs can read stats and send small commands without custom syscalls.
4. **Why add Python graphs?** Seeing allocations/free memory as a graph makes fragmentation and pressure easier to explain during the viva.
5. **Can we show per-process info?** Yes—extend the module to record `current->pid` per allocation or read `/proc/<pid>/smaps` from Python for per-process plots.

## Upgrade ideas (if you need extra credit)
1. Add a read-only `/proc/memsim_stats` with per-allocator totals and most recent timestamp.
2. Emit tracepoints or printk markers and watch them with `trace-cmd` for a richer live demo.
3. Expand the visualizer with more panels (e.g., bar chart per allocator) if you want bonus marks.
