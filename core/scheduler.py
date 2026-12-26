# รัน alert engine แบบ sleep-based loop แยกจาก Streamlit เพื่อใช้ CPU ต่ำ
from __future__ import annotations

import argparse
import logging
import os
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Event

from core.alerts import AlertEngine
from core.classroom import sync_if_due
from core.db import DEFAULT_DB_PATH
from core.message_watch import poll
from core.notify import retry_waiting

LOGGER = logging.getLogger(__name__)


class SchedulerAlreadyRunning(RuntimeError):
    """Another scheduler already serves this database."""


@contextmanager
def scheduler_lock(db_path: str | Path) -> Iterator[None]:
    """Hold a file lock that the OS releases even after a crash."""
    path = Path(f"{db_path}.scheduler.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock_file:
        try:
            if os.name == "nt":
                import msvcrt

                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise SchedulerAlreadyRunning("ตัวเตือนทำงานอยู่แล้ว") from error
        # Closing the file releases the lock on both systems.
        yield


def is_scheduler_running(db_path: str | Path = DEFAULT_DB_PATH) -> bool:
    try:
        with scheduler_lock(db_path):
            return False
    except SchedulerAlreadyRunning:
        return True


def run_scheduler(
    db_path: str | Path = DEFAULT_DB_PATH,
    interval_seconds: int = 60,
    stop_event: Event | None = None,
) -> None:
    event = stop_event or Event()
    with scheduler_lock(db_path):
        engine = AlertEngine(db_path)
        while not event.is_set():
            try:
                # First, so that reminders use fresh deadlines.
                sync_if_due(db_path)
            except (OSError, ValueError, sqlite3.Error):
                LOGGER.exception("Classroom sync failed; trying again later")
            try:
                poll(engine)
            except (OSError, ValueError, sqlite3.Error):
                LOGGER.exception("Message check failed; trying again next round")
            try:
                engine.evaluate()
            except (OSError, ValueError, sqlite3.Error):
                # A locked database or a config typo must not end all reminders.
                LOGGER.exception("Reminder check failed; trying again next round")
            try:
                retry_waiting(db_path)
            except (OSError, ValueError, sqlite3.Error):
                LOGGER.exception("Late notifications were not sent; trying again next round")
            event.wait(max(30, min(60, interval_seconds)))


def main() -> int:
    parser = argparse.ArgumentParser(description="MasterControl alert scheduler")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    parser.add_argument("--interval", type=int, default=60)
    args = parser.parse_args()
    try:
        run_scheduler(args.db, args.interval)
    except SchedulerAlreadyRunning as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
