# รัน alert engine แบบ sleep-based loop แยกจาก Streamlit เพื่อใช้ CPU ต่ำ
from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from pathlib import Path
from threading import Event

from core.alerts import AlertEngine
from core.chat_mode import run_approved
from core.classroom import sync_if_due
from core.db import DEFAULT_DB_PATH
from core.message_watch import poll
from core.notify import retry_waiting
from core.scheduler_lock import SchedulerAlreadyRunning, scheduler_lock

LOGGER = logging.getLogger(__name__)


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
                run_approved(db_path)
            except (OSError, ValueError, sqlite3.Error):
                LOGGER.exception("Approved Gaming Mode was not applied")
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
