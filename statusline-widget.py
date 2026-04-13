#!/usr/bin/env python3
"""Claude Code statusLine hook — writes rate limits to JSON for SwiftBar widget.
Only writes when it has actual rate_limits data (non-null)."""

import json
import sys
import os
from datetime import datetime, timezone

STATUS_FILE = os.path.expanduser("~/.claude/usage-status.json")


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, EOFError):
        print("5h: N/A")
        return

    rate_limits = data.get("rate_limits") or {}
    five_hour = rate_limits.get("five_hour") or {}
    seven_day = rate_limits.get("seven_day") or {}

    five_pct = five_hour.get("used_percentage")
    five_resets = five_hour.get("resets_at")
    seven_pct = seven_day.get("used_percentage")

    # Only write if we have actual rate_limits data
    if five_pct is not None:
        cost = data.get("cost") or {}
        session_cost = cost.get("total_cost_usd", 0)

        status = {
            "five_hour_pct": five_pct,
            "seven_day_pct": seven_pct,
            "resets_at": five_resets,
            "session_cost": session_cost,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        try:
            tmp = STATUS_FILE + ".tmp"
            with open(tmp, "w") as f:
                json.dump(status, f)
            os.replace(tmp, STATUS_FILE)
        except OSError:
            pass

        reset_str = ""
        if five_resets:
            reset_time = datetime.fromtimestamp(five_resets)
            reset_str = f" | Reset: {reset_time.strftime('%H:%M')}"
        print(f"5h: {five_pct:.0f}%{reset_str}")
    else:
        print("5h: ...")


if __name__ == "__main__":
    main()
