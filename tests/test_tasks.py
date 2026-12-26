# ทดสอบกำหนดส่ง การปิดงาน และคำขอโหมดเล่นเกมที่บอกงานใกล้กำหนด
from datetime import datetime, timedelta

import pytest

from core.alerts import AlertEngine
from core.commands import handle_command
from core.db import execute, fetch_one, init_db
from core.tasks import add_task, due_soon, parse_task

NOW = datetime(2026, 12, 25, 12, 0)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("อ่านหนังสือ", ("อ่านหนังสือ", None)),
        ("read due 3 books", ("read due 3 books", None)),
        ("ส่งรายงาน due 2026-12-30 18:00", ("ส่งรายงาน", "2026-12-30T18:00:00")),
        ("ส่งรายงาน DUE 2026-12-30", ("ส่งรายงาน", "2026-12-30T23:59:00")),
    ],
)
def test_parse_task(text, expected):
    assert parse_task(text, NOW) == expected


@pytest.mark.parametrize("due", ["2026-13-01", "2026-12-30 25:00", "2569-12-30", "2026-12-25 11:00"])
def test_bad_deadlines_are_rejected_instead_of_ignored(due):
    with pytest.raises(ValueError):
        parse_task(f"x due {due}", NOW)


@pytest.mark.parametrize("command", ["done task", "remove task"])
def test_closed_task_stops_its_reminder(tmp_path, command):
    db = tmp_path / "db.sqlite"
    init_db(db)
    task_id = add_task("ส่งรายงาน", "2026-12-25T13:00:00", db)
    engine = AlertEngine(db, tmp_path / "none.toml", lambda: NOW, lambda *_: {})
    assert len(engine.evaluate()) == 1
    assert handle_command(f"{command} {task_id}", db)["ok"] is True
    assert engine.active_events() == []
    assert engine.evaluate(NOW + timedelta(minutes=20)) == []
    assert due_soon(NOW, db_path=db) == []
    assert handle_command(f"{command} 99", db)["ok"] is False
    assert handle_command(f"{command} x", db)["ok"] is False


def test_due_soon_includes_overdue_but_not_later_or_finished_tasks(tmp_path):
    db = tmp_path / "db.sqlite"
    init_db(db)
    for name, due in (("late", -1), ("soon", 3), ("later", 48), ("none", None)):
        add_task(name, (NOW + timedelta(hours=due)).isoformat() if due else None, db)
    finished = add_task("finished", NOW.isoformat(), db)
    execute("UPDATE tasks SET status = 'done' WHERE id = ?", (finished,), db)
    assert [task["description"] for task in due_soon(NOW, db_path=db)] == ["late", "soon"]


def test_gaming_request_stores_tasks_that_are_due(tmp_path, monkeypatch):
    db = tmp_path / "db.sqlite"
    init_db(db)
    add_task("ส่งรายงาน", (datetime.now() + timedelta(hours=3)).isoformat(), db)
    monkeypatch.setattr("core.commands.plan_mode", lambda _name: {"mode": "gaming", "close": []})
    assert handle_command("gaming mode", db)["plan"]["due_soon"][0]["description"] == "ส่งรายงาน"
    assert "ส่งรายงาน" in fetch_one("SELECT details FROM action_log", db_path=db)["details"]
