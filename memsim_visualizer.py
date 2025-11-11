#!/usr/bin/env python3
"""Lightweight matplotlib viewer for /proc/memsim with verbose comments."""

# Student roles kept for viva reference.
# Student A - owns the proc reader function and CLI parsing.
# Student B - owns the deque buffers and optional CSV logger.
# Student C - owns the matplotlib update loop and annotations.

import argparse  # handle command-line arguments
from collections import deque  # bounded queues for recent samples
from datetime import datetime  # timestamp for CSV logging

import matplotlib.animation as animation  # drives the periodic update callback
import matplotlib.pyplot as plt  # plotting interface

PROC_PATH = "/proc/memsim"  # path exposed by the kernel module
REFRESH_MS = 1000  # refresh the plot once per second
MAX_POINTS = 120  # keep two minutes of history when sampling once per second


def read_totals():
    """Parse total allocation, free RAM, and block count from /proc/memsim.

    Student A wrote this function to keep the kernel interaction minimal and clear.
    """

    try:
        with open(PROC_PATH, "r", encoding="utf-8") as handle:  # safe file open
            lines = handle.readlines()  # grab entire snapshot for simple parsing
    except OSError as err:  # kernel module may not be loaded or permissions missing
        print(f"Cannot read {PROC_PATH}: {err}")  # report error to the student
        return None  # signal failure to caller

    total = free = None  # keep placeholders for metrics we care about
    count = 0  # number of active blocks seen
    for line in lines:  # read each line emitted by the kernel module
        if line.startswith("total_bytes="):
            total = int(line.split("=", 1)[1])  # convert to integer bytes
        elif line.startswith("system_free="):
            free = int(line.split("=", 1)[1])  # convert to integer bytes
        elif line.startswith("id="):
            count += 1  # increment count for every allocation entry
    if total is None or free is None:  # kernel output missing key lines
        return None
    return total / (1024 * 1024), free / (1024 * 1024), count  # convert to MB


def main():
    """Parse arguments, wire up the plot, and start the animation loop.

    Student A created the CLI portion, Student B set up buffers/log file, and
    Student C completed the plotting initialisation here.
    """

    parser = argparse.ArgumentParser(description="Live memsim monitor")  # CLI intro
    parser.add_argument("--log-file", help="optional CSV log of totals (MB)")  # Student B option
    parser.add_argument("--duration", type=int, default=0,  # Student C: optional auto-stop
                        help="stop after N samples (0 = run forever)")
    args = parser.parse_args()  # produce namespace of parsed arguments

    log_handle = None  # default: no logging
    if args.log_file:  # enable logging when user supplies a path
        log_handle = open(args.log_file, "a", encoding="utf-8")  # append to file
        if log_handle.tell() == 0:  # file was empty, so write header
            log_handle.write("timestamp,total_mb,free_mb,alloc_count\n")

    totals = deque(maxlen=MAX_POINTS)  # Student B: circular buffer for allocated MB
    frees = deque(maxlen=MAX_POINTS)  # Student B: circular buffer for free MB
    counts = deque(maxlen=MAX_POINTS)  # Student B: track number of allocations

    fig, ax = plt.subplots()  # Student C: set up plotting canvas
    ln_total, = ax.plot([], [], "r-", label="Allocated MB")  # red line for module usage
    ln_free, = ax.plot([], [], "g-", label="System free MB")  # green line for system free
    ax.set_xlabel("Samples (1/s)")  # label X axis
    ax.set_ylabel("MB")  # label Y axis
    ax.grid(True)  # show background grid for readability
    ax.legend(loc="upper right")  # place legend neatly
    text_box = ax.text(0.02, 0.95, "", transform=ax.transAxes, va="top")  # overlay summary

    sample_count = {"value": 0, "limit": args.duration}  # track how many updates have run

    def update(_):
        """Fetch new data, update plots, and optionally stop the animation.

        Student C assembled this inner loop while reusing Student A/B helpers.
        """

        metrics = read_totals()  # Student A: pull snapshot from kernel
        if metrics is None:  # kernel not ready, keep previous plot state
            return ln_total, ln_free
        total_mb, free_mb, alloc_count = metrics  # unpack tuple values
        totals.append(total_mb)  # append for history plot
        frees.append(free_mb)  # append system free history
        counts.append(alloc_count)  # track active allocation count

        if log_handle:  # Student B: optionally write CSV row
            log_handle.write(f"{datetime.now().isoformat()},{total_mb:.2f},{free_mb:.2f},{alloc_count}\n")
            log_handle.flush()  # flush so data is safe even if interrupted

        xs_idx = range(len(totals))  # simple integer X axis representing sample index
        ln_total.set_data(xs_idx, totals)  # update red line points
        ln_free.set_data(xs_idx, frees)  # update green line points

        ymax = max(max(totals) if totals else 1, max(frees) if frees else 1)  # compute y-limit
        ax.set_xlim(0, max(10, len(totals)))  # expand x-axis when history grows
        ax.set_ylim(0, ymax * 1.2)  # leave headroom for labels
        current = totals[-1] if totals else 0  # latest allocated MB
        free_now = frees[-1] if frees else 0  # latest free MB
        allocs_now = counts[-1] if counts else 0  # latest allocation count
        text_box.set_text(  # refresh overlay text
            f"current alloc: {current:.1f} MB\nfree memory: {free_now:.1f} MB\nactive blocks: {allocs_now}")

        sample_count["value"] += 1  # increase update count
        if sample_count["limit"] and sample_count["value"] >= sample_count["limit"]:
            plt.close(fig)  # Student C: auto-close plot when duration reached
        return ln_total, ln_free  # tell FuncAnimation which artists changed

    animation.FuncAnimation(fig, update, interval=REFRESH_MS, blit=False)  # start loop
    plt.title("memsim monitor")  # title for figure window
    plt.tight_layout()  # ensure layout looks neat
    plt.show()  # block until window closes

    if log_handle:  # tidy up file handle when we exit
        log_handle.close()


if __name__ == "__main__":  # allow import without executing main
    main()  # run the visualiser when invoked directly
