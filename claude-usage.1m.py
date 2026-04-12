#!/usr/bin/env python3
"""SwiftBar plugin — Claude Code usage monitor.

Shows 5-hour window usage percentage. Account-wide (all devices).
When window is exhausted (100%), shows estimated API cost.
Auto-refreshes by spawning a brief interactive Claude session via PTY.

<swiftbar.hideAbout>true</swiftbar.hideAbout>
<swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
<swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
"""

import json
import os
import pty
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

STATUS_FILE = os.path.expanduser("~/.claude/usage-status.json")
CLAUDE_PROJECTS_DIR = os.path.expanduser("~/.claude/projects")
CLAUDE_CLI = os.path.expanduser("~/.local/bin/claude")

# Pricing per million tokens (May 2025)
PRICING = {
    "opus": {"input": 15.0, "output": 75.0, "cache_write": 18.75, "cache_read": 1.50},
    "sonnet": {"input": 3.0, "output": 15.0, "cache_write": 3.75, "cache_read": 0.30},
    "haiku": {"input": 0.80, "output": 4.0, "cache_write": 1.0, "cache_read": 0.08},
}

AUTO_REFRESH_STALE_MINUTES = 5  # auto-refresh if data older than this


def classify_model(model_str):
    if not model_str:
        return "opus"
    m = model_str.lower()
    if "sonnet" in m:
        return "sonnet"
    if "haiku" in m:
        return "haiku"
    return "opus"


def fmt_cost(c):
    if c >= 0.01:
        return f"${c:.2f}"
    return f"${c:.3f}"


def fmt_tokens(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def color_for_pct(pct):
    if pct >= 80:
        return "#FF3B30"
    if pct >= 50:
        return "#FF9500"
    return "#34C759"


def load_status():
    try:
        with open(STATUS_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def get_age_minutes(status):
    updated = status.get("updated_at")
    if not updated:
        return None
    try:
        updated_dt = datetime.fromisoformat(updated)
        return (datetime.now(timezone.utc) - updated_dt).total_seconds() / 60
    except (ValueError, TypeError):
        return None


def fmt_age(minutes):
    if minutes is None:
        return "sconosciuto"
    if minutes < 1:
        return "ora"
    if minutes < 60:
        return f"{int(minutes)} min fa"
    hours = minutes / 60
    if hours < 24:
        return f"{int(hours)}h fa"
    return f"{int(hours / 24)}g fa"


def refresh_via_pty(timeout=15):
    """Spawn a brief interactive Claude session via PTY to trigger statusLine hook."""
    if not os.path.isfile(CLAUDE_CLI):
        return False

    try:
        initial_mtime = os.path.getmtime(STATUS_FILE)
    except OSError:
        initial_mtime = 0

    child_pid, master_fd = pty.fork()

    if child_pid == 0:
        os.execv(CLAUDE_CLI, [CLAUDE_CLI])
        os._exit(1)

    start = time.time()
    updated = False

    while time.time() - start < timeout:
        time.sleep(1)
        try:
            while True:
                try:
                    os.read(master_fd, 4096)
                except OSError:
                    break
        except Exception:
            pass
        try:
            if os.path.getmtime(STATUS_FILE) > initial_mtime:
                updated = True
                break
        except OSError:
            pass

    try:
        os.write(master_fd, b"/exit\n")
        time.sleep(0.5)
    except OSError:
        pass

    try:
        os.kill(child_pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        os.waitpid(child_pid, 0)
    except ChildProcessError:
        pass

    try:
        os.close(master_fd)
    except OSError:
        pass

    return updated


def calculate_api_cost_after(timestamp_epoch):
    if not timestamp_epoch or not os.path.isdir(CLAUDE_PROJECTS_DIR):
        return 0.0, 0, 0

    cutoff = datetime.fromtimestamp(timestamp_epoch, tz=timezone.utc)
    total_cost = 0.0
    total_input = 0
    total_output = 0

    for jsonl_path in Path(CLAUDE_PROJECTS_DIR).rglob("*.jsonl"):
        try:
            with open(jsonl_path) as f:
                for line in f:
                    if '"type": "assistant"' not in line:
                        continue
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    ts_str = record.get("timestamp")
                    if not ts_str:
                        continue
                    try:
                        ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    except (ValueError, TypeError):
                        continue
                    if ts <= cutoff:
                        continue
                    msg = record.get("message") or {}
                    usage = msg.get("usage") or {}
                    model_family = classify_model(msg.get("model"))
                    pricing = PRICING.get(model_family, PRICING["opus"])
                    inp = usage.get("input_tokens", 0)
                    out = usage.get("output_tokens", 0)
                    cw = usage.get("cache_creation_input_tokens", 0)
                    cr = usage.get("cache_read_input_tokens", 0)
                    cost = (
                        inp * pricing["input"] / 1_000_000
                        + out * pricing["output"] / 1_000_000
                        + cw * pricing["cache_write"] / 1_000_000
                        + cr * pricing["cache_read"] / 1_000_000
                    )
                    total_cost += cost
                    total_input += inp + cw + cr
                    total_output += out
        except OSError:
            continue

    return total_cost, total_input, total_output


def print_footer(status):
    print("---")
    updated = status.get("updated_at", "") if status else ""
    if updated:
        age = get_age_minutes(status)
        age_str = fmt_age(age)
        try:
            upd_dt = datetime.fromisoformat(updated)
            upd_local = upd_dt.astimezone()
            print(f"Aggiornato: {upd_local.strftime('%H:%M')} ({age_str}) | size=11 color=gray")
        except (ValueError, TypeError):
            pass
    print("Aggiorna ora | refresh=true")


def main():
    status = load_status()
    age = get_age_minutes(status) if status else None

    # Auto-refresh if data is stale
    if status is None or (age is not None and age > AUTO_REFRESH_STALE_MINUTES):
        refresh_via_pty(timeout=15)
        status = load_status()
        age = get_age_minutes(status) if status else None

    if not status:
        print("\U0001f9e0 --")
        print("---")
        print("Nessun dato disponibile | size=13")
        print_footer(None)
        return

    five_pct = status.get("five_hour_pct")
    seven_pct = status.get("seven_day_pct")
    resets_at = status.get("resets_at")
    session_cost = status.get("session_cost", 0)

    is_stale = age is not None and age > 60
    stale_suffix = " \u25CB" if is_stale else ""

    reset_str = ""
    reset_remaining = ""
    if resets_at:
        try:
            reset_time = datetime.fromtimestamp(resets_at)
            reset_str = reset_time.strftime("%H:%M")
            remaining = (reset_time - datetime.now()).total_seconds()
            if remaining > 0:
                hours = int(remaining // 3600)
                mins = int((remaining % 3600) // 60)
                reset_remaining = f"{hours}h {mins}m" if hours > 0 else f"{mins}m"
        except (OSError, ValueError):
            pass

    if five_pct is None:
        print("\U0001f9e0 ...")
        print("---")
        print("In attesa dei dati rate limit... | size=13")
        print_footer(status)
        return

    if five_pct >= 100:
        api_cost, api_in, api_out = calculate_api_cost_after(resets_at - 5 * 3600 if resets_at else 0)
        cost_display = fmt_cost(api_cost) if api_cost > 0 else fmt_cost(session_cost)
        print(f"\U0001f9e0 {cost_display}{stale_suffix} | color=#FF3B30")
        print("---")
        print("Consumo account (tutti i dispositivi) | size=11 color=gray")
        print("---")
        print("Finestra 5h esaurita | size=14 color=#FF3B30")
        if api_cost > 0:
            print(f"Costo API: {fmt_cost(api_cost)} ({fmt_tokens(api_in)} in, {fmt_tokens(api_out)} out) | size=12 font=Menlo")
        if reset_str:
            reset_info = f"Reset: {reset_str}"
            if reset_remaining:
                reset_info += f" (tra {reset_remaining})"
            print(f"{reset_info} | size=12")
        if seven_pct is not None:
            print("---")
            print(f"Finestra 7 giorni: {seven_pct:.0f}% | size=12")
        print_footer(status)
        return

    color = color_for_pct(five_pct)
    print(f"\U0001f9e0 {five_pct:.0f}%{stale_suffix} | color={color}")
    print("---")
    print("Consumo account (tutti i dispositivi) | size=11 color=gray")
    print("---")
    print(f"Finestra 5 ore: {five_pct:.0f}% | size=14 color={color}")
    if reset_str:
        reset_info = f"Reset: {reset_str}"
        if reset_remaining:
            reset_info += f" (tra {reset_remaining})"
        print(f"{reset_info} | size=12")
    if seven_pct is not None:
        print("---")
        seven_color = color_for_pct(seven_pct)
        print(f"Finestra 7 giorni: {seven_pct:.0f}% | size=13 color={seven_color}")
    if session_cost:
        print("---")
        print(f"Costo sessione: {fmt_cost(session_cost)} | size=12 font=Menlo")
    print_footer(status)


if __name__ == "__main__":
    main()
