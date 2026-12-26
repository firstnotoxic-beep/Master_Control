# ทดสอบว่าตัวเตือนรันได้ตัวเดียวและไม่ล้มเมื่อเกิดปัญหาชั่วคราว
import sqlite3
from threading import Event

import pytest

from core import scheduler
from core.scheduler_lock import is_scheduler_running


def test_only_one_scheduler_runs_per_database(tmp_path):
    db = tmp_path / "db.sqlite"
    assert is_scheduler_running(db) is False
    with scheduler.scheduler_lock(db):
        assert is_scheduler_running(db) is True
        with pytest.raises(scheduler.SchedulerAlreadyRunning):
            scheduler.run_scheduler(db)
        assert is_scheduler_running(tmp_path / "other.sqlite") is False
    assert is_scheduler_running(db) is False


def test_a_failed_check_does_not_stop_later_reminders(tmp_path, monkeypatch):
    stop = Event()
    checks = []

    class FakeEngine:
        def __init__(self, _db):
            pass

        def evaluate(self):
            checks.append(1)
            if len(checks) == 1:
                raise sqlite3.OperationalError("database is locked")
            stop.set()

    monkeypatch.setattr(scheduler, "AlertEngine", FakeEngine)
    monkeypatch.setattr(scheduler, "poll", lambda _engine: 0)
    retries = []
    monkeypatch.setattr(scheduler, "retry_waiting", lambda _db: retries.append(1))
    monkeypatch.setattr(stop, "wait", lambda _seconds: None)
    scheduler.run_scheduler(tmp_path / "db.sqlite", stop_event=stop)
    assert len(checks) == len(retries) == 2
