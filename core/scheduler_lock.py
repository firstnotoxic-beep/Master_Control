# กันไม่ให้ตัวเตือนรันซ้ำสองตัวบนฐานข้อมูลเดียวกัน
from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from core.db import DEFAULT_DB_PATH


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
