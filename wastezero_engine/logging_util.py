"""Verbose, unbuffered, timestamped logging utilities for WasteZero AI."""

from __future__ import annotations

import datetime
import sys


def log(message: str, level: str = "INFO") -> None:
    """Emit a timestamped log line with flush=True."""
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    stream = sys.stderr if level in ("WARN", "ERROR") else sys.stdout
    print(f"[{ts}] [{level}] {message}", file=stream, flush=True)
