# ทดสอบการเตือนครั้งเดียวและคำสั่งที่เกี่ยวข้อง ด้วยเวลาจำลอง
from datetime import datetime, timedelta

import pytest

from core.alerts import AlertEngine
from core.commands import handle_command
from core.db import fetch_one, init_db
from core.reminders import (
    add_reminder,
    cancel_reminder,
    parse_remind_at,
    waiting_reminders,
)

EIGHT_PM = datetime(2026, 12, 27, 20, 0)


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "db.sqlite"
    init_db(path)
    return path


def make_engine(db, tmp_path, config=None):
    path = tmp_path / "alerts.toml"
    path.write_text(config or "[morning_brief]\nenabled = false\n", encoding="utf-8")
    sent = []
    return AlertEngine(db, path, lambda: EIGHT_PM, lambda *args: sent.append(args[:2])), sent


def test_reminder_is_sent_once_at_its_time(db, tmp_path):
    engine, sent = make_engine(db, tmp_path)
    add_reminder("กินยา", EIGHT_PM.isoformat(), db)
    engine.evaluate(EIGHT_PM - timedelta(minutes=1))
    assert sent == []
    for minutes in (0, 1, 30, 24 * 60):
        engine.evaluate(EIGHT_PM + timedelta(minutes=minutes))
    assert sent == [("เตือน", "กินยา")]


def test_missed_reminder_is_sent_when_the_pc_starts_and_says_it_is_late(db, tmp_path):
    engine, sent = make_engine(db, tmp_path)
    add_reminder("กินยา", EIGHT_PM.isoformat(), db)
    engine.evaluate(EIGHT_PM + timedelta(days=2))
    engine.evaluate(EIGHT_PM + timedelta(days=2, minutes=1))
    assert sent == [("เตือนช้า", "กินยา\n(ตั้งไว้ 27/12 20:00)")]


def test_reminder_ignores_quiet_hours(db, tmp_path):
    engine, sent = make_engine(db, tmp_path)
    at_two = EIGHT_PM.replace(day=28, hour=2)
    add_reminder("ตื่น", at_two.isoformat(), db)
    engine.evaluate(at_two)
    assert len(sent) == 1


def test_config_typo_does_not_stop_a_reminder(db, tmp_path):
    engine, sent = make_engine(db, tmp_path, "[broken")
    add_reminder("กินยา", EIGHT_PM.isoformat(), db)
    with pytest.raises(ValueError):
        engine.evaluate(EIGHT_PM)
    assert len(sent) == 1


def test_a_crash_before_the_reminder_is_marked_does_not_repeat_it(db, tmp_path, monkeypatch):
    engine, sent = make_engine(db, tmp_path)
    add_reminder("กินยา", EIGHT_PM.isoformat(), db)
    with monkeypatch.context() as patch:
        patch.setattr("core.alerts.mark_sent", lambda *_args: None)
        engine.evaluate(EIGHT_PM)
    engine.evaluate(EIGHT_PM + timedelta(minutes=1))
    assert len(sent) == 1
    assert waiting_reminders(db) == []


def test_cancelled_reminder_is_not_sent(db, tmp_path):
    engine, sent = make_engine(db, tmp_path)
    reminder_id = add_reminder("กินยา", EIGHT_PM.isoformat(), db)
    assert cancel_reminder(reminder_id, db) == "กินยา"
    assert cancel_reminder(reminder_id, db) is None
    engine.evaluate(EIGHT_PM)
    assert sent == []


@pytest.mark.parametrize("text", ["2026-12-27", "20:00", "2026-12-27 19:00", "2569-12-27 21:00", "2026-13-01 10:00"])
def test_unclear_or_past_times_are_rejected(text):
    with pytest.raises(ValueError):
        parse_remind_at(text, EIGHT_PM)


def test_reminder_commands(db):
    assert handle_command("remind ดู TV at home at 2099-01-02 20:00", db)["ok"] is True
    listed = handle_command("list reminders", db)
    assert [item["text"] for item in listed["reminders"]] == ["ดู TV at home"]
    reminder_id = listed["reminders"][0]["id"]
    for bad in ("remind กินยา", "remind x at 2099-01-02", "cancel reminder x", "cancel reminder 99"):
        assert handle_command(bad, db)["ok"] is False
    assert handle_command(f"cancel reminder {reminder_id}", db)["ok"] is True
    assert handle_command("list reminders", db)["reminders"] == []
    row = fetch_one("SELECT risk_level FROM action_log WHERE action = 'add_reminder'", db_path=db)
    assert row["risk_level"] == "LOW"
