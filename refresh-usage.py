#!/usr/bin/env python3
"""Spawns a brief interactive Claude Code session via PTY to trigger statusLine hook."""

import os
import pty
import signal
import sys
import time

CLAUDE_CLI = os.path.expanduser("~/.local/bin/claude")
STATUS_FILE = os.path.expanduser("~/.claude/usage-status.json")
LOCK_FILE = STATUS_FILE + ".refreshing"
TIMEOUT = 15


def main():
    if not os.path.isfile(CLAUDE_CLI):
        sys.exit(1)

    try:
        initial_mtime = os.path.getmtime(STATUS_FILE)
    except OSError:
        initial_mtime = 0

    # pty.fork() properly sets up child with slave PTY as controlling terminal
    child_pid, master_fd = pty.fork()

    if child_pid == 0:
        # Child: exec claude
        os.execv(CLAUDE_CLI, [CLAUDE_CLI])
        os._exit(1)

    # Parent: wait for hook to update the file
    start = time.time()
    updated = False

    while time.time() - start < TIMEOUT:
        time.sleep(1)
        try:
            # Drain master_fd to prevent child from blocking on write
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

    # Send /exit then kill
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

    # Remove lock file
    try:
        os.unlink(LOCK_FILE)
    except OSError:
        pass


if __name__ == "__main__":
    try:
        main()
    finally:
        # Always clean up lock
        try:
            os.unlink(LOCK_FILE)
        except OSError:
            pass
