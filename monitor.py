"""
AI Usage Monitor
Runs as a background process, sampling the active window every POLL_INTERVAL
seconds and logging AI-tool usage to SQLite.
"""

import sys
import time
import logging

import ctypes

import psutil
import win32gui
import win32process

import config
import database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def get_idle_seconds() -> float:
    """Return seconds since the last keyboard or mouse input."""
    info = _LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
    return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) / 1000.0


def get_active_window():
    """Return (process_name, window_title) for the current foreground window."""
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None, ""
        title = win32gui.GetWindowText(hwnd)
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        proc = psutil.Process(pid)
        return proc.name(), title
    except Exception:
        return None, ""


def classify(process_name: str, window_title: str) -> str | None:
    """Return the matching tool name, or None if not an AI tool."""
    pname = (process_name or "").lower()
    title = (window_title or "").lower()

    for tool in config.TOOLS:
        # Check process name
        if pname not in [p.lower() for p in tool["process_names"]]:
            continue

        # Check title keywords if required
        if tool["title_required"]:
            if not any(kw in title for kw in tool["title_keywords"]):
                continue

        return tool["name"]

    return None


def run():
    database.init_db()
    log.info("Monitor started — polling every %ds", config.POLL_INTERVAL)

    last_tool = None
    was_idle = False

    while True:
        idle = get_idle_seconds()

        if idle >= config.IDLE_THRESHOLD:
            if not was_idle:
                log.info("User idle (%.0fs) — pausing tracking", idle)
                was_idle = True
            last_tool = None
            time.sleep(config.POLL_INTERVAL)
            continue

        if was_idle:
            log.info("User returned after %.0fs idle", idle)
            was_idle = False

        pname, title = get_active_window()
        tool = classify(pname, title)

        if tool:
            if tool != last_tool:
                log.info("Active tool: %s  (process=%s, title=%r)", tool, pname, title[:60])
            database.log_activity(tool)
        else:
            if last_tool is not None:
                log.info("No AI tool active (process=%s)", pname)

        last_tool = tool
        time.sleep(config.POLL_INTERVAL)


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        log.info("Monitor stopped.")
        sys.exit(0)
