# ทดสอบสรุปเช้า การหมดอายุของการเตือนเก่า และการไม่บันทึกลิงก์ลับ
from datetime import datetime, timedelta

import pytest
import requests

from core import notify
from core.alerts import AlertEngine
from core.brief import build_brief
from core.db import execute, fetch_all, init_db
from core.startup import script
from core.tasks import add_task

MORNING = datetime(2026, 12, 25, 7, 0)


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "db.sqlite"
    init_db(path)
    return path


def make_engine(db, tmp_path):
    sent = []
    engine = AlertEngine(db, tmp_path / "none.toml", lambda: MORNING, lambda *args: sent.append(args) or {})
    return engine, sent


def test_brief_separates_today_overdue_week_and_undated(db):
    for name, due in (
        ("วันนี้", "2026-12-25T18:00:00"), ("สาย", "2026-12-24T18:00:00"),
        ("อาทิตย์นี้", "2027-01-01T09:00:00"), ("ไกล", "2027-01-02T09:00:00"), ("ลอย", None),
    ):
        add_task(name, due, db)
    assert build_brief(MORNING, db).splitlines() == [
        "ส่งวันนี้ 1 งาน", "- 18:00 วันนี้", "เลยกำหนด 1 งาน", "- 24/12 สาย",
        "ส่งใน 7 วัน 1 งาน", "- 01/01 09:00 อาทิตย์นี้", "ไม่มีกำหนดส่ง 1 งาน",
    ]


def test_brief_does_not_call_a_failed_sync_an_empty_day(db):
    assert build_brief(MORNING, db) == "ไม่มีงานที่ต้องส่งใน 7 วัน"
    execute("INSERT INTO settings (key, value) VALUES ('classroom_problem', 'หลุด')", db_path=db)
    assert "ระวัง: หลุด" in build_brief(MORNING, db)


def test_brief_is_sent_once_each_morning(db, tmp_path):
    engine, sent = make_engine(db, tmp_path)
    for minutes in (-1, 0, 1, 60, 299, 301, 24 * 60):
        engine.evaluate(MORNING + timedelta(minutes=minutes))
    assert [item[0] for item in sent] == ["Morning brief"] * 2
    active = engine.active_events()
    assert [row["event_date"] for row in active] == ["2026-12-26"]


def test_early_deadline_notice_comes_once_but_close_deadlines_repeat(db, tmp_path):
    engine, sent = make_engine(db, tmp_path)
    add_task("รายงาน", (MORNING + timedelta(hours=13)).isoformat(), db)
    for minutes in range(5 * 60, 10 * 60, 15):
        engine.evaluate(MORNING + timedelta(minutes=minutes))
    assert len(sent) == 1
    for minutes in (11 * 60, 11 * 60 + 15):
        engine.evaluate(MORNING + timedelta(minutes=minutes))
    assert len(sent) == 3


def test_failed_discord_message_does_not_store_the_webhook(db, monkeypatch, caplog):
    def fail(*_args):
        raise requests.HTTPError("404 for url: https://discord.com/api/webhooks/1/secret")

    monkeypatch.setattr(notify, "_send_windows_toast", lambda *_args: None)
    monkeypatch.setattr(notify, "_send_discord", fail)
    assert notify.send_notification("t", "m", db_path=db)["discord"] == "failed"
    stored = [tuple(row) for row in fetch_all("SELECT * FROM notifications", db_path=db)]
    assert "secret" not in str(stored) + caplog.text


def test_startup_script_quotes_paths():
    text = script("C:/my 100% app/pythonw.exe", "C:/โปรเจกต์ A")
    assert 'start "" /d "C:/โปรเจกต์ A" "C:/my 100%% app/pythonw.exe" -m core.scheduler' in text
