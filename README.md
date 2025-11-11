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

Microsoft Windows [Version 10.0.26100.6584]
(c) Microsoft Corporation. All rights reserved.

C:\Users\universe>sudo apt install build-essential linux-headers-$(uname -r)
Sudo is disabled on this machine. To enable it, go to the Developer Settings page in the Settings app

C:\Users\universe>ssh universe@8.6.3.21
The authenticity of host '8.6.3.21 (8.6.3.21)' can't be established.
ED25519 key fingerprint is SHA256:H/beQbzUUnhCd0NT/cAs+qls2yYS17EqTk8g2XKvg0M.
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? yes
Warning: Permanently added '8.6.3.21' (ED25519) to the list of known hosts.
universe@8.6.3.21's password:
Welcome to Ubuntu 24.04.3 LTS (GNU/Linux 6.14.0-28-generic x86_64)

 * Documentation:  https://help.ubuntu.com
 * Management:     https://landscape.canonical.com
 * Support:        https://ubuntu.com/pro

Expanded Security Maintenance for Applications is not enabled.

160 updates can be applied immediately.
81 of these updates are standard security updates.
To see these additional updates run: apt list --upgradable

35 additional security updates can be applied with ESM Apps.
Learn more about enabling ESM Apps service at https://ubuntu.com/esm


The list of available updates is more than a week old.
To check for new updates run: sudo apt update
universe@lenovo21:~$ cd Desktop
universe@lenovo21:~/Desktop$ mkdir os_miniproject
universe@lenovo21:~/Desktop$ cd os_miniproject
universe@lenovo21:~/Desktop/os_miniproject$ gcc --version
gcc (Ubuntu 13.3.0-6ubuntu2~24.04) 13.3.0
Copyright (C) 2023 Free Software Foundation, Inc.
This is free software; see the source for copying conditions.  There is NO
warranty; not even for MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

universe@lenovo21:~/Desktop/os_miniproject$ python --version
Python 3.12.3
universe@lenovo21:~/Desktop/os_miniproject$ ls
Makefile  memsim_kmod.c  memsim_visualizer.py
universe@lenovo21:~/Desktop/os_miniproject$ lsb_release -a
No LSB modules are available.
Distributor ID: Ubuntu
Description:    Ubuntu 24.04.3 LTS
Release:        24.04
Codename:       noble
universe@lenovo21:~/Desktop/os_miniproject$ gcc memsim_kmod.c
memsim_kmod.c:11:10: fatal error: linux/init.h: No such file or directory
   11 | #include <linux/init.h>        /* needed for module_init / module_exit macros */
      |          ^~~~~~~~~~~~~~
compilation terminated.
universe@lenovo21:~/Desktop/os_miniproject$ ls
Makefile  memsim_kmod.c  memsim_visualizer.py
universe@lenovo21:~/Desktop/os_miniproject$ gcc memsim_kmod.c
memsim_kmod.c:11:10: fatal error: linux/init.h: No such file or directory
   11 | #include <linux/init.h>        /* needed for module_init / module_exit macros */
      |          ^~~~~~~~~~~~~~
compilation terminated.
universe@lenovo21:~/Desktop/os_miniproject$ ls
init.h  Makefile  memsim_kmod.c  memsim_visualizer.py
universe@lenovo21:~/Desktop/os_miniproject$ gcc memsim_kmod.c
memsim_kmod.c:11:10: fatal error: linux/init.h: No such file or directory
   11 | #include <linux/init.h>        /* needed for module_init / module_exit macros */
      |          ^~~~~~~~~~~~~~
compilation terminated.
universe@lenovo21:~/Desktop/os_miniproject$
