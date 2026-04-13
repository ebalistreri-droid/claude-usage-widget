#!/usr/bin/env python3
"""SwiftBar plugin — Claude Code usage monitor.

Shows 5-hour rate limit window. Reads cached status instantly,
kicks off background refresh when data is stale.

<swiftbar.hideAbout>true</swiftbar.hideAbout>
<swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
<swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

STATUS_FILE = os.path.expanduser("~/.claude/usage-status.json")
LOCK_FILE = STATUS_FILE + ".refreshing"
REFRESH_SCRIPT = os.path.expanduser("~/.claude/hooks/refresh-usage.py")
STALE_MINUTES = 2


def color_for_pct(pct):
    if pct >= 80:
        return "#FF3B30"
    if pct >= 50:
        return "#FF9500"
    return "#34C759"


def fmt_cost(c):
    return f"${c:.2f}" if c >= 0.01 else f"${c:.3f}"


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
        return "?"
    if minutes < 1:
        return "ora"
    if minutes < 60:
        return f"{int(minutes)}min fa"
    hours = minutes / 60
    return f"{int(hours)}h fa" if hours < 24 else f"{int(hours / 24)}g fa"


def start_background_refresh():
    """Launch PTY refresh in background (non-blocking)."""
    if not os.path.isfile(REFRESH_SCRIPT):
        return
    # Don't start if already refreshing
    if os.path.isfile(LOCK_FILE):
        try:
            age = (datetime.now().timestamp() - os.path.getmtime(LOCK_FILE))
            if age < 30:  # lock is fresh, refresh in progress
                return
            # Stale lock, remove it
            os.unlink(LOCK_FILE)
        except OSError:
            pass
    try:
        with open(LOCK_FILE, "w") as f:
            f.write(str(os.getpid()))
        subprocess.Popen(
            [sys.executable, REFRESH_SCRIPT],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        pass


def fmt_reset(resets_at):
    if not resets_at:
        return "", ""
    try:
        reset_time = datetime.fromtimestamp(resets_at)
        reset_str = reset_time.strftime("%H:%M")
        remaining = (reset_time - datetime.now()).total_seconds()
        if remaining > 0:
            hours = int(remaining // 3600)
            mins = int((remaining % 3600) // 60)
            rem_str = f"{hours}h {mins}m" if hours > 0 else f"{mins}m"
        else:
            rem_str = ""
        return reset_str, rem_str
    except (OSError, ValueError):
        return "", ""


def main():
    status = load_status()
    age = get_age_minutes(status) if status else None

    # Kick off background refresh if stale
    if status is None or (age is not None and age > STALE_MINUTES):
        start_background_refresh()

    # No data at all
    if not status:
        print("\U0001f9e0 --")
        print("---")
        print("Caricamento... | size=13")
        print("---")
        print("Aggiorna | refresh=true")
        return

    five_pct = status.get("five_hour_pct")
    seven_pct = status.get("seven_day_pct")
    resets_at = status.get("resets_at")
    session_cost = status.get("session_cost", 0)

    is_stale = age is not None and age > STALE_MINUTES
    stale_suffix = " \u25CB" if is_stale else ""

    reset_str, reset_remaining = fmt_reset(resets_at)
    reset_line = ""
    if reset_str:
        reset_line = f"Reset: {reset_str}"
        if reset_remaining:
            reset_line += f" (tra {reset_remaining})"

    # No percentage yet
    if five_pct is None:
        print(f"\U0001f9e0 \u2713{stale_suffix} | color=#34C759")
        print("---")
        print("Consumo account | size=11 color=gray")
        print("---")
        print("Stato: attivo | size=14 color=#34C759")
        if reset_line:
            print(f"{reset_line} | size=12")
    elif five_pct >= 100:
        cost_str = fmt_cost(session_cost) if session_cost else "100%"
        print(f"\U0001f9e0 {cost_str}{stale_suffix} | color=#FF3B30")
        print("---")
        print("Consumo account | size=11 color=gray")
        print("---")
        print("Finestra 5h esaurita | size=14 color=#FF3B30")
        if reset_line:
            print(f"{reset_line} | size=12")
    else:
        color = color_for_pct(five_pct)
        print(f"\U0001f9e0 {five_pct:.0f}%{stale_suffix} | color={color}")
        print("---")
        print("Consumo account | size=11 color=gray")
        print("---")
        print(f"Finestra 5 ore: {five_pct:.0f}% | size=14 color={color}")
        if reset_line:
            print(f"{reset_line} | size=12")

    if seven_pct is not None:
        print("---")
        print(f"Finestra 7 giorni: {seven_pct:.0f}% | size=13 color={color_for_pct(seven_pct)}")

    # Footer
    print("---")
    if age is not None:
        print(f"Aggiornato: {fmt_age(age)} | size=11 color=gray")
    if is_stale:
        print("Aggiornamento in corso... | size=11 color=gray")
    print("Aggiorna | refresh=true")


if __name__ == "__main__":
    main()
