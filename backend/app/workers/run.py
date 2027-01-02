"""Worker process: runs the scheduler and executes durable jobs.

python -m app.workers.run            # loop forever
python -m app.workers.run --once     # schedule + drain ready jobs once (cron / tests)
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import signal
import socket

from app.core import jobs
from app.core.config import get_settings
from app.core.config_check import enforce_startup
from app.core.db import dispose_engine, get_sessionmaker
from app.core.middleware import configure_logging
from app.ops import status
from app.workers import health, tasks  # noqa: F401  (tasks registers handlers)
from app.workers.scheduler import schedule_due

log = logging.getLogger("rova.worker")


# In restricted recovery mode (after a restore) only the jobs that delete data run: nothing is sent or bought.
RECOVERY_KINDS = ["account_cleanup", "media_file_delete"]


async def drain(worker_id: str, max_jobs: int = 500, stop: asyncio.Event | None = None) -> int:
    n = 0
    while n < max_jobs and not (stop is not None and stop.is_set()):
        health.beat()
        kinds = RECOVERY_KINDS if status.read_recovery_state(get_settings())["restricted"] else None
        if not await jobs.run_one(worker_id, kinds):
            break
        n += 1
    return n


async def main(once: bool) -> None:
    configure_logging(get_settings().log_level)
    enforce_startup(get_settings(), "worker")
    worker_id = f"{socket.gethostname()}:{os.getpid()}"
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    try:
        while True:
            health.beat()
            async with get_sessionmaker()() as s:
                await schedule_due(s)
                await s.commit()
            ran = await drain(worker_id, stop=stop)
            if once or stop.is_set():
                break
            if ran == 0:
                try:
                    await asyncio.wait_for(stop.wait(), timeout=5)
                except TimeoutError:
                    pass
    finally:
        await dispose_engine()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    asyncio.run(main(ap.parse_args().once))
