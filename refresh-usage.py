#!/usr/bin/env python3
"""Spawns a brief interactive Claude Code session via PTY to get fresh rate_limits.
Sends a minimal prompt to trigger an API call, then the statusLine hook writes the file."""

import os
import pty
import signal
import sys
import time

CLAUDE_CLI = os.path.expanduser("~/.local/bin/claude")
STATUS_FILE = os.path.expanduser("~/.claude/usage-status.json")
LOCK_FILE = STATUS_FILE + ".refreshing"
TIMEOUT = 25


def main():
    if not os.path.isfile(CLAUDE_CLI):
        return

    try:
        initial_mtime = os.path.getmtime(STATUS_FILE)
    except OSError:
        initial_mtime = 0

    child_pid, master_fd = pty.fork()

    if child_pid == 0:
        os.execv(CLAUDE_CLI, [CLAUDE_CLI])
        os._exit(1)

    # Wait for claude to initialize, then send a minimal prompt
    time.sleep(5)
    try:
        # Drain any startup output
        while True:
            try:
                os.read(master_fd, 4096)
            except OSError:
                break
    except Exception:
        pass

    # Send a tiny prompt to trigger an API call
    try:
        os.write(master_fd, b"ok\n")
    except OSError:
        pass

    # Wait for statusLine hook to update the file
    start = time.time()
    updated = False

    while time.time() - start < TIMEOUT:
        time.sleep(1)
        # Drain output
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
                # Check if rate_limits are actually populated (not null)
                try:
                    import json
                    with open(STATUS_FILE) as f:
                        data = json.load(f)
                    if data.get("five_hour_pct") is not None:
                        updated = True
                        break
                except (json.JSONDecodeError, OSError):
                    pass
        except OSError:
            pass

    # Exit
    try:
        os.write(master_fd, b"/exit\n")
        time.sleep(1)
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


if __name__ == "__main__":
    try:
        main()
    finally:
        try:
            os.unlink(LOCK_FILE)
        except OSError:
            pass
