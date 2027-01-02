"""Worker liveness check for process supervision: python -m app.workers.health

The worker touches a heartbeat file between jobs and on every idle loop. The file is in the process's own temporary
directory, so each worker container reports only itself. Exit 1 when it is missing or older than MAX_AGE_SECONDS.
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

MAX_AGE_SECONDS = 120
HEARTBEAT = Path(tempfile.gettempdir()) / "rova-worker-heartbeat"


def beat() -> None:
    HEARTBEAT.touch()


def healthy(now: float | None = None) -> bool:
    try:
        age = (time.time() if now is None else now) - HEARTBEAT.stat().st_mtime
    except OSError:
        return False
    return age <= MAX_AGE_SECONDS


if __name__ == "__main__":
    sys.exit(0 if healthy() else 1)
