#!/usr/bin/env python3
"""Matplotlib dashboard for the memsim kernel/service text output."""

import argparse  # handle command-line arguments
import atexit
from collections import deque  # bounded queues for recent samples
from datetime import datetime  # timestamp for CSV logging
import os
import subprocess
import sys
import time

import matplotlib.animation as animation  # drives the periodic update callback
import matplotlib.pyplot as plt  # plotting interface
from matplotlib.widgets import Button
import platform
import urllib.request
import urllib.error
import re

DEFAULT_PROC_PATH = "/proc/memsim"  # path exposed by the kernel module on Linux
DEFAULT_HTTP_ENDPOINT = "http://127.0.0.1:8765/memsim"  # service URL used on Windows
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
SCENARIO_PRESETS = {
    "1": {
        "name": "Steady workload (x1)",
        "script": os.path.join(SCRIPTS_DIR, "memsim_workload.py"),
        "args": ["--intensity", "1.0"],
    },
    "2": {
        "name": "Heavy workload (x2)",
        "script": os.path.join(SCRIPTS_DIR, "memsim_workload.py"),
        "args": ["--intensity", "2.0"],
    },
    "3": {
        "name": "Pulse generator",
        "script": os.path.join(SCRIPTS_DIR, "memsim_pulse.py"),
        "args": ["--interval", "1.0"],
    },
}


def default_source():
    # Switch between real /proc file and HTTP simulator based on platform.
    if platform.system().lower().startswith('win'):
        return 'http', DEFAULT_HTTP_ENDPOINT
    return 'proc', DEFAULT_PROC_PATH


MODE, PROC_PATH = default_source()
REFRESH_MS = 1000  # refresh the plot once per second
MAX_POINTS = 120  # keep two minutes of history when sampling once per second


def read_totals(endpoint=None):
    """Return aggregated simulator metrics from either /proc or the HTTP service.

    The function yields a tuple containing totals (MB), free memory (MB), active
    block count, per-allocator usage (MB), per-component usage (MB), and the
    most recent raw text lines for reference.
    """
    # Read lines from either a proc file or an HTTP endpoint
    if MODE == 'proc':
        try:
            with open(PROC_PATH, "r", encoding="utf-8") as handle:
                lines = handle.readlines()
        except OSError as err:
            print(f"Cannot read {PROC_PATH}: {err}")
            return None
    else:
        url = endpoint or PROC_PATH
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                data = resp.read().decode('utf-8')
            lines = data.splitlines(True)
        except urllib.error.URLError as err:
            print(f"Cannot reach {url}: {err}")
            return None

    total = free = None
    count = 0
    # breakdown per allocator method and per-component tag
    method_breakdown = {"kmalloc": 0, "vmalloc": 0, "pages": 0}
    component_breakdown = {}
    recent_lines = []
    for line in lines:
        l = line.strip()
        if not l:
            continue
        recent_lines.append(l)
        if l.startswith("total_bytes="):
            try:
                total = int(l.split("=", 1)[1])
            except Exception:
                total = None
        elif l.startswith("system_free="):
            try:
                free = int(l.split("=", 1)[1])
            except Exception:
                free = None
        elif l.startswith("id="):
            count += 1
            # try to parse size and method tokens from the id line
            # expected format: id=<n> size=<bytes> method=<method> addr=<...>
            try:
                parts = l.split()
                size = 0
                method = None
                tag = None
                for p in parts:
                    if p.startswith("size="):
                        size = int(p.split("=", 1)[1])
                    elif p.startswith("method="):
                        method = p.split("=", 1)[1]
                    elif p.startswith("tag="):
                        tag = p.split("=", 1)[1]
                if method in method_breakdown:
                    method_breakdown[method] += size
                if tag:
                    component_breakdown[tag] = component_breakdown.get(tag, 0) + size
            except Exception:
                pass
    # keep only the last 12 recent lines
    recent_lines = recent_lines[-12:]
    if total is None or free is None:
        return None
    # return totals in MB, count, per-method breakdown in MB, per-component breakdown in MB, and recent lines
    methods_mb = {k: v / (1024 * 1024) for k, v in method_breakdown.items()}
    comps_mb = {k: v / (1024 * 1024) for k, v in component_breakdown.items()}
    return (
        total / (1024 * 1024),
        free / (1024 * 1024),
        count,
        methods_mb,
        comps_mb,
        recent_lines,
    )


def send_http_command(url, command):
    """POST a raw memsim command string to the HTTP simulator endpoint."""

    data = command.strip().encode("utf-8")
    if not data:
        return False, "Command was empty"
    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            payload = resp.read().decode("utf-8")
        return True, payload.strip() or "OK"
    except Exception as exc:  # urllib mixes URLError/HTTPError; catch broadly
        return False, f"POST failed: {exc}"


def main():
    """Parse arguments, wire up the plot, and start the animation loop.

    Student A created the CLI portion, Student B set up buffers/log file, and
    Student C completed the plotting initialisation here.
    """

    parser = argparse.ArgumentParser(description="Live memsim monitor")
    parser.add_argument("--log-file", help="optional CSV log of totals (MB)")
    parser.add_argument("--duration", type=int, default=0,
                        help="stop after N samples (0 = run forever)")
    parser.add_argument("--save-png", help="optional path to save a PNG of the final figure")
    parser.add_argument("--save-frames", help="directory to save per-sample PNG frames when running headless")
    parser.add_argument("--headless", action="store_true", help="run without opening a GUI and save PNG (requires --save-png or --save-frames)")
    parser.add_argument("--warn-mb", type=float, default=256.0,
                        help="warning threshold for allocated memory in MB (0 to disable)")
    parser.add_argument("--alert-mb", type=float, default=512.0,
                        help="alert threshold for allocated memory in MB (0 to disable)")
    args = parser.parse_args()  # produce namespace of parsed arguments

    log_handle = None  # default: no logging
    if args.log_file:
        log_handle = open(args.log_file, "a", encoding="utf-8")
        if log_handle.tell() == 0:
            log_handle.write("timestamp,total_mb,free_mb,alloc_count\n")

    totals = deque(maxlen=MAX_POINTS)
    frees = deque(maxlen=MAX_POINTS)
    counts = deque(maxlen=MAX_POINTS)
    component_history = {}  # component name -> deque of historical MB samples

    # Layout overview:
    # Row 1: total vs free memory over time
    # Row 2: current sample split by allocator API (kmalloc/vmalloc/pages)
    # Row 3: rolling composition per component tag (stacked area)
    # Row 4: split pane – quick help on the left, recent log lines on the right
    # Row 5: clickable buttons for the most common commands
    fig = plt.figure(figsize=(11, 9))
    gs = fig.add_gridspec(5, 1, height_ratios=[3.2, 1.0, 1.6, 1.2, 0.7], hspace=0.25)

    ax = fig.add_subplot(gs[0])
    ln_total, = ax.plot([], [], "r-", label="Allocated MB")
    ln_free, = ax.plot([], [], "g-", label="System free MB")
    ax.set_xlabel("Samples (1/s)")
    ax.set_ylabel("MB")
    ax.grid(True)
    ax.legend(loc="upper right")
    ax.set_title("Total memory vs free memory")

    base_status_box_style = dict(boxstyle="round", facecolor="white", alpha=0.6, edgecolor="none")
    status_box = ax.text(
        0.02, 0.95, "",
        transform=ax.transAxes,
        va="top",
        family="monospace",
        bbox=base_status_box_style.copy(),
    )

    warn_level = max(0.0, args.warn_mb)
    alert_level = max(0.0, args.alert_mb)
    if warn_level and alert_level and warn_level > alert_level:
        warn_level, alert_level = alert_level, warn_level

    warn_line = alert_line = None
    if warn_level:
        warn_line = ax.axhline(warn_level, color="#f7b500", linestyle="--", linewidth=1.0, label="_nolegend_")
    if alert_level:
        alert_line = ax.axhline(alert_level, color="#d32f2f", linestyle="-.", linewidth=1.2, label="_nolegend_")
    alert_patches = []

    ax_bar = fig.add_subplot(gs[1])
    ax_bar.set_ylabel("MB")
    ax_bar.set_title("Allocation by method (latest sample)")
    methods = ["kmalloc", "vmalloc", "pages"]
    bars = ax_bar.bar(methods, [0, 0, 0], color=["#ff9999", "#99ff99", "#9999ff"])
    bar_labels = [
        ax_bar.text(rect.get_x() + rect.get_width() / 2.0, 0, "0 MB", ha="center", va="bottom", fontsize="small")
        for rect in bars
    ]

    ax_comp = fig.add_subplot(gs[2])
    ax_comp.set_ylabel("MB")
    ax_comp.set_title("Component mix (stacked history)")
    ax_comp.grid(True)

    info_grid = gs[3].subgridspec(1, 2, width_ratios=[1.2, 1.0], wspace=0.08)
    ax_info = fig.add_subplot(info_grid[0, 0])
    ax_log = fig.add_subplot(info_grid[0, 1])
    ax_info.axis("off")
    ax_log.axis("off")
    info_text = ax_info.text(
        0.01, 0.99, "",
        transform=ax_info.transAxes,
        va="top",
        family="monospace",
        fontsize=10,
    )
    info_text.set_text(
        "Keyboard: i=command  p=32MB pulse  1/2/3=scenarios  0=stop\n"
        "Buttons: Pulse (32 MB for ~5s), Scenario 1/2/3, Stop"
    )
    log_text = ax_log.text(
        0.01, 0.99, "",
        transform=ax_log.transAxes,
        va="top",
        family="monospace",
    )
    log_text.set_text("Waiting for data...")

    button_grid = gs[4].subgridspec(1, 5, width_ratios=[1.0, 1.0, 1.0, 1.0, 1.1], wspace=0.2)
    ax_btn_pulse = fig.add_subplot(button_grid[0, 0])
    ax_btn_s1 = fig.add_subplot(button_grid[0, 1])
    ax_btn_s2 = fig.add_subplot(button_grid[0, 2])
    ax_btn_s3 = fig.add_subplot(button_grid[0, 3])
    ax_btn_stop = fig.add_subplot(button_grid[0, 4])
    for ax_btn in (ax_btn_pulse, ax_btn_s1, ax_btn_s2, ax_btn_s3, ax_btn_stop):
        ax_btn.set_xticks([])
        ax_btn.set_yticks([])
        for spine in ax_btn.spines.values():
            spine.set_visible(False)

    sample_count = {"value": 0, "limit": args.duration}  # track how many updates have run
    # prediction/artists storage so we can clear them each update
    pred_artists = []
    feedback_state = {"text": "Ready.", "alert": ""}
    if MODE != "http":
        feedback_state["text"] = "Keyboard shortcuts require the HTTP service backend."

    scenario_state = {"proc": None, "name": "", "notified": False}
    pulse_state = {"id": None, "expires": 0}
    pulse_size_bytes = 32 * 1024 * 1024  # 32 MB pulse for clearer visual impact
    pulse_hold_updates = 5  # keep pulse live for ~5 seconds before freeing

    def stop_scenario(message=None):
        proc = scenario_state["proc"]
        if proc and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        scenario_state["proc"] = None
        scenario_state["name"] = ""
        scenario_state["notified"] = False
        if message:
            feedback_state["text"] = message

    atexit.register(stop_scenario)

    def start_scenario(key):
        if MODE != "http":
            feedback_state["text"] = "Scenarios need the HTTP service (Windows simulator)."
            return
        spec = SCENARIO_PRESETS.get(key)
        if not spec:
            return
        script_path = spec["script"]
        if not os.path.exists(script_path):
            feedback_state["text"] = f"Missing script: {script_path}"
            return
        stop_scenario()
        cmd = [sys.executable, script_path] + spec.get("args", [])
        try:
            proc = subprocess.Popen(cmd)
        except OSError as err:
            feedback_state["text"] = f"Failed to start: {err}"
            return
        scenario_state["proc"] = proc
        scenario_state["name"] = spec.get("name", f"Scenario {key}")
        scenario_state["notified"] = False
        feedback_state["text"] = f"Started {scenario_state['name']}. Press 0 to stop."

    def trigger_pulse():
        if MODE != "http":
            feedback_state["text"] = "Pulse shortcut available only with the HTTP service."
            return
        if pulse_state["id"] is not None:
            feedback_state["text"] = "Pulse already active; waiting to free."
            return
        size = pulse_size_bytes
        method = "pages" if size > 2 * 1024 * 1024 else "vmalloc" if size > 256 * 1024 else "kmalloc"
        cmd = f"alloc {size} {method} tag=manual_pulse"
        ok, message = send_http_command(PROC_PATH, cmd)
        if ok:
            match = re.search(r"id=(\d+)", message)
            if match:
                block_id = match.group(1)
                pulse_state["id"] = int(block_id)
                pulse_state["expires"] = sample_count["value"] + pulse_hold_updates
                size_mb = size / (1024 * 1024)
                feedback_state["text"] = f"Pulse allocated id {block_id} ({size_mb:.1f} MB)"
            else:
                feedback_state["text"] = message or "Pulse allocated (id unavailable)"
        else:
            feedback_state["text"] = message
        print(f"pulse command -> {message}")

    def halt_scenario():
        if scenario_state["proc"]:
            stop_scenario("Scenario stopped.")
        else:
            feedback_state["text"] = "No scenario to stop."

    def handle_key(event):
        """Allow the user to inject commands or quick pulses without leaving the GUI."""

        key = (event.key or "").lower()
        if key == "i":
            if MODE != "http":
                feedback_state["text"] = "Manual commands available only with the HTTP service."
                return
            try:
                command = input("Enter memsim command (e.g. 'alloc 4096 kmalloc'): ")
            except EOFError:
                feedback_state["text"] = "Input cancelled."
                return
            ok, message = send_http_command(PROC_PATH, command)
            feedback_state["text"] = message
            print(f"memsim command -> {command!r}: {message}")
        elif key == "p":
            trigger_pulse()
        elif key in ("1", "2", "3"):
            start_scenario(key)
        elif key == "0":
            halt_scenario()

    if not args.headless:
        fig.canvas.mpl_connect("key_press_event", handle_key)

    button_refs = []

    def _make_button(ax_btn, label, callback, color="#f4f4f4", hover="#dbeafe", fontsize=9):
        ax_btn.set_facecolor("#fefefe")
        btn = Button(ax_btn, label)
        btn.label.set_fontsize(fontsize)
        btn.color = color
        btn.hovercolor = hover
        btn.on_clicked(callback)
        button_refs.append(btn)
        return btn

    _make_button(ax_btn_pulse, "Pulse\n32 MB", lambda _evt: trigger_pulse(), color="#ffe0e6", hover="#ffc1d6")
    _make_button(ax_btn_s1, "Scenario 1\nSteady", lambda _evt: start_scenario("1"))
    _make_button(ax_btn_s2, "Scenario 2\nHeavy", lambda _evt: start_scenario("2"))
    _make_button(ax_btn_s3, "Scenario 3\nPulse", lambda _evt: start_scenario("3"))
    _make_button(ax_btn_stop, "Stop\nScenario", lambda _evt: halt_scenario(), color="#e8eaf6", hover="#d1d9ff")

    def update(_):
        """Fetch new data, update plots, and optionally stop the animation.

        Student C assembled this inner loop while reusing Student A/B helpers.
        """

        metrics = read_totals()
        if metrics is None:  # kernel not ready, keep previous plot state
            return ln_total, ln_free
        # unpack tuple values from read_totals
        total_mb, free_mb, alloc_count, method_mb, component_mb, recent_lines = metrics
        totals.append(total_mb)  # append for history plot
        frees.append(free_mb)  # append system free history
        counts.append(alloc_count)  # track active allocation count

        if log_handle:
            log_handle.write(f"{datetime.now().isoformat()},{total_mb:.2f},{free_mb:.2f},{alloc_count}\n")
            log_handle.flush()  # flush so data is safe even if interrupted

        xs_idx = range(len(totals))  # simple integer X axis representing sample index
        ln_total.set_data(xs_idx, totals)  # update red line points
        ln_free.set_data(xs_idx, frees)  # update green line points

        ymax_candidates = [max(totals) if totals else 0, max(frees) if frees else 0]
        if warn_level:
            ymax_candidates.append(warn_level)
        if alert_level:
            ymax_candidates.append(alert_level * 1.1)
        ymax = max(ymax_candidates) if ymax_candidates else 1
        ymax = max(1, ymax)
        ax.set_xlim(0, max(10, len(totals)))  # expand x-axis when history grows
        ax.set_ylim(0, ymax * 1.2)  # leave headroom for labels

        # highlight threshold regions to make spikes obvious
        try:
            for patch in alert_patches:
                patch.remove()
        except Exception:
            pass
        alert_patches.clear()
        if warn_level and ymax > warn_level:
            upper_warn = alert_level if alert_level and alert_level > warn_level else ymax * 1.05
            upper_warn = max(upper_warn, warn_level)
            alert_patches.append(ax.axhspan(warn_level, upper_warn, facecolor="#ffe082", alpha=0.18, zorder=0))
        if alert_level and ymax > alert_level:
            alert_patches.append(ax.axhspan(alert_level, ymax * 1.05, facecolor="#ffab91", alpha=0.22, zorder=0))

        current = totals[-1] if totals else 0  # latest allocated MB
        free_now = frees[-1] if frees else 0  # latest free MB
        allocs_now = counts[-1] if counts else 0  # latest allocation count
        status_box.set_text(
            f"allocated: {current:6.1f} MB\n"
            f"free:      {free_now:6.1f} MB\n"
            f"active blocks: {allocs_now:5d}"
        )
        if alert_level and current >= alert_level:
            status_box.set_bbox({**base_status_box_style, "facecolor": "#ffcdd2"})
            feedback_state["alert"] = f"ALERT: allocated {current:.1f} MB >= {alert_level:.1f} MB"
        elif warn_level and current >= warn_level:
            status_box.set_bbox({**base_status_box_style, "facecolor": "#fff9c4"})
            feedback_state["alert"] = f"Warning: allocated {current:.1f} MB >= {warn_level:.1f} MB"
        else:
            status_box.set_bbox(base_status_box_style.copy())
            feedback_state["alert"] = ""

        # update per-method bar chart using current sample breakdown
        try:
            method_vals = [method_mb.get(m, 0.0) for m in methods]
            for rect, label, val in zip(bars, bar_labels, method_vals):
                rect.set_height(val)
                label.set_text(f"{val:.1f} MB")
                label.set_y(val)
            ymax_bar = max(method_vals) if method_vals else 0
            ax_bar.set_ylim(0, max(1.0, ymax_bar * 1.2))
            if ymax_bar > 0:
                ticks = [0.0, ymax_bar / 2.0, ymax_bar]
                ax_bar.set_yticks([round(t, 2) for t in ticks])
            else:
                ax_bar.set_yticks([0, 0.5, 1.0])
        except Exception:
            pass

        # update per-component history and stacked area
        try:
            history_len = len(totals)
            for comp in component_mb.keys():
                if comp not in component_history:
                    component_history[comp] = deque([0.0] * max(0, history_len - 1), maxlen=MAX_POINTS)
            # append current values (0 for missing components)
            for comp, dq in list(component_history.items()):
                dq.append(component_mb.get(comp, 0.0))
            # prepare stacked arrays ordered by name
            comp_names = list(component_history.keys())
            comp_series = [list(component_history[name]) for name in comp_names]
            if comp_series:
                ax_comp.cla()
                ax_comp.stackplot(range(len(comp_series[0])), *comp_series, labels=comp_names, alpha=0.7)
                ax_comp.legend(loc='upper right', fontsize='small')
                total_per_sample = [sum(vals) for vals in zip(*comp_series)] if comp_series and comp_series[0] else [0]
                ymax_comp = max(total_per_sample) if total_per_sample else 0
                ax_comp.set_ylim(0, max(1.0, ymax_comp * 1.2))
                ax_comp.set_ylabel("MB")
                ax_comp.set_title("Component mix (stacked history)")
                ax_comp.grid(True)
        except Exception:
            pass

        # update recent textual lines for quick inspection
        try:
            text_lines = ("\n".join(recent_lines[-8:]))
            log_text.set_text(text_lines)
        except Exception:
            pass

        if MODE == "http" and pulse_state["id"] is not None and sample_count["value"] >= pulse_state["expires"]:
            free_cmd = f"free {pulse_state['id']}"
            ok, msg = send_http_command(PROC_PATH, free_cmd)
            if ok:
                feedback_state["text"] = f"Pulse alloc/free cycle complete (id {pulse_state['id']})"
            else:
                feedback_state["text"] = f"Pulse free failed: {msg}"
            pulse_state["id"] = None
            pulse_state["expires"] = 0

        proc = scenario_state["proc"]
        if proc and proc.poll() is not None and not scenario_state["notified"]:
            feedback_state["text"] = f"Scenario '{scenario_state['name']}' exited (code {proc.returncode})."
            scenario_state["notified"] = True
            scenario_state["proc"] = None
            scenario_state["name"] = ""

        instruction_lines = ["Keyboard: i=command  p=32MB pulse  1/2/3=scenarios  0=stop"]
        instruction_lines.append("Buttons: Pulse (32 MB ~5s), Scenario 1/2/3, Stop")
        if MODE != "http":
            instruction_lines.append("Manual commands/scenarios need the HTTP simulator.")
        else:
            scenario_summary = ", ".join(f"{key}: {spec['name']}" for key, spec in SCENARIO_PRESETS.items())
            instruction_lines.append(f"Scenarios: {scenario_summary}")
        running = scenario_state.get("name")
        proc_active = scenario_state.get("proc")
        if proc_active and proc_active.poll() is None and running:
            instruction_lines.append(f"Running: {running}")
        text_line = feedback_state.get("text")
        if text_line:
            instruction_lines.append(text_line)
        alert_line = feedback_state.get("alert")
        if alert_line:
            instruction_lines.append(alert_line)
        info_text.set_text("\n".join(line for line in instruction_lines if line))

        # simple linear regression on totals to predict short-term trend
        # remove previous prediction artists
        try:
            for a in pred_artists:
                try:
                    a.remove()
                except Exception:
                    pass
        except Exception:
            pass
        pred_artists.clear()

        if len(totals) >= 3:
            xs = list(range(len(totals)))
            ys = list(totals)
            n = len(xs)
            x_mean = sum(xs) / n
            y_mean = sum(ys) / n
            num = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys))
            den = sum((x - x_mean) ** 2 for x in xs)
            slope = num / den if den else 0.0
            intercept = y_mean - slope * x_mean
            # forecast next few points (30s)
            forecast_len = min(30, MAX_POINTS)
            xs_future = list(range(len(totals), len(totals) + forecast_len))
            ys_future = [slope * x + intercept for x in xs_future]
            # plot predicted dashed line on main axes
            p, = ax.plot(xs_future, ys_future, 'r--', alpha=0.6)
            pred_artists.append(p)
            # moving average (simple) over last few samples
            window = min(5, len(ys))
            if window >= 2:
                mav = []
                for i in range(len(ys)):
                    start = max(0, i - window + 1)
                    mav.append(sum(ys[start:i+1]) / (i - start + 1))
                m, = ax.plot(xs, mav, 'b-.', alpha=0.7)
                pred_artists.append(m)

        sample_count["value"] += 1  # increase update count
        if sample_count["limit"] and sample_count["value"] >= sample_count["limit"]:
            plt.close(fig)  # Student C: auto-close plot when duration reached
        return ln_total, ln_free  # tell FuncAnimation which artists changed

    # Create the animation only when running with a GUI. For headless
    # mode we run the update loop manually and save a PNG; creating a
    # FuncAnimation in headless runs can trigger GC warnings.
    if not args.headless:
        ani = animation.FuncAnimation(fig, update, interval=REFRESH_MS, blit=False, cache_frame_data=False)  # keep reference so animation stays alive
    plt.title("memsim monitor")  # title for figure window
    plt.tight_layout(rect=(0, 0.03, 1, 0.98))  # ensure layout looks neat while leaving space for buttons

    # Headless mode: run update loop programmatically for the requested number
    # of samples and save the PNG without opening a GUI. This is useful for
    # automated scenario runs where a display may be unavailable or when we
    # want to capture an image directly.
    if args.headless and (args.save_png or args.save_frames):
        if args.duration <= 0:
            samples = 60
        else:
            samples = args.duration
        # prepare frames directory if requested
        frames_dir = None
        if args.save_frames:
            frames_dir = os.path.abspath(args.save_frames)
            try:
                os.makedirs(frames_dir, exist_ok=True)
            except Exception as e:
                print(f"Failed to create frames dir {frames_dir}: {e}")
                frames_dir = None

        for i in range(samples):
            update(None)
            # optionally save per-sample frame (use index for ordering)
            if frames_dir:
                try:
                    frame_path = os.path.join(frames_dir, f"frame_{i:04d}.png")
                    fig.savefig(frame_path)
                except Exception as e:
                    print(f"Failed to save frame {i} to {frames_dir}: {e}")
            # sleep between samples so the service has time to respond if needed
            time.sleep(REFRESH_MS / 1000.0)
        # if a single final PNG requested, save it as well
        if args.save_png:
            try:
                fig.savefig(args.save_png)
                print(f"Saved final figure to {args.save_png}")
            except Exception as e:
                print(f"Failed to save PNG {args.save_png}: {e}")
    else:
        plt.show()  # block until window closes (auto-closed when --duration reached)

    stop_scenario()

    if log_handle:  # tidy up file handle when we exit
        log_handle.close()


if __name__ == "__main__":  # allow import without executing main
    main()  # run the visualiser when invoked directly
