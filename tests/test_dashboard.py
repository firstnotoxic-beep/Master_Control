# ทดสอบ dashboard ทั้ง 4 หน้าด้วยฐานข้อมูลชั่วคราว ไม่แตะโปรเซสจริง
import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app import ui
from core.approval import create_approval, pending
from core.db import DEFAULT_DB_PATH, execute, fetch_one, init_db
from core.scheduler import scheduler_lock

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["today", "machine", "approvals", "system"]


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    shutil.copytree(ROOT / "skills", tmp_path / "skills")
    init_db()
    return AppTest.from_file(str(ROOT / "app" / "dashboard.py"), default_timeout=20).run()


def open_page(app, name):
    app.switch_page(f"views/{name}.py").run()
    assert not app.exception
    return app


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def texts(app):
    return "\n".join(item.value for item in app.text)


@pytest.mark.parametrize("name", PAGES)
def test_pages_render_on_an_empty_database(app, name):
    open_page(app, name)


def test_task_form_adds_a_task(app):
    next(item for item in app.text_input if item.label == "งานใหม่").input("อ่านหนังสือ")
    click(app, "เพิ่มงาน")
    row = fetch_one("SELECT description, due_at FROM tasks")
    assert (row["description"], row["due_at"]) == ("อ่านหนังสือ", None)
    click(app, "เสร็จแล้ว")
    assert fetch_one("SELECT status FROM tasks")["status"] == "done"


def test_task_form_saves_the_deadline(app):
    due = date.today() + timedelta(days=2)
    next(item for item in app.text_input if item.label == "งานใหม่").input("ส่งรายงาน")
    app.date_input[0].set_value(due)
    click(app, "เพิ่มงาน")
    assert fetch_one("SELECT due_at FROM tasks")["due_at"] == f"{due}T23:59:00"


def test_today_warns_when_no_scheduler_is_running(app):
    assert any("ตัวเตือนยังไม่ทำงาน" in item.value for item in app.warning)
    with scheduler_lock(DEFAULT_DB_PATH):
        app.run()
        assert not app.warning


def test_cpu_reading_measures_its_own_interval(app, monkeypatch):
    # Without an interval, a reading in a new Streamlit thread is meaningless.
    monkeypatch.setattr("psutil.cpu_percent", lambda interval=None: 5.0 if interval else 0.0)
    open_page(app, "machine")
    click(app, "อ่านค่าตอนนี้")
    assert app.metric[0].value == "5%"


def test_mode_is_requested_then_runs_only_after_approval(app, monkeypatch):
    plan = {
        "mode": "gaming", "protected": [], "skipped": [],
        "close": [{"name": "Notepad.exe", "pid": 7, "ram_mb": 1, "restore_path": None}],
    }
    calls = []

    def fake_apply(approved, _db):
        calls.append(approved)
        return {"ok": True, "results": [{"name": "Notepad.exe", "status": "still running"}]}

    monkeypatch.setattr("core.commands.plan_mode", lambda _name: dict(plan))
    monkeypatch.setattr(ui, "apply_mode", fake_apply)
    open_page(app, "machine")
    click(app, "โหมดเล่นเกม")
    assert len(pending()) == 1 and calls == []

    open_page(app, "approvals")
    assert "ปิด Notepad.exe (PID 7)" in texts(app)
    click(app, "อนุมัติและเริ่ม")
    assert calls[0]["close"] == plan["close"]
    assert "ยังทำงานอยู่" in texts(app)
    assert any("ไม่สำเร็จ" in item.value for item in app.markdown)


def test_rejecting_runs_nothing(app, monkeypatch):
    monkeypatch.setattr(ui, "execute_approved_skill", lambda *_: pytest.fail("must not run"))
    create_approval("skill.demo.go", json.dumps({"params": {"to": "x"}}), "HIGH")
    open_page(app, "approvals")
    click(app, "ไม่อนุมัติ")
    assert fetch_one("SELECT status FROM approvals")["status"] == "cancelled"


def test_expired_request_shows_an_error_instead_of_crashing(app):
    approval_id = create_approval("test_medium", "stub", "MEDIUM")
    item = pending()[0]
    execute("UPDATE approvals SET created_at = datetime('now', '-25 hours') WHERE id = ?", (approval_id,))
    ok, message = ui.approve_and_run(item)
    assert ok is False
    assert "หมดอายุ" in message


def test_skill_needs_review_before_it_can_be_enabled(app):
    open_page(app, "system")
    assert app.button(key="enable-quick_note").disabled
    app.checkbox(key="reviewed-quick_note").check().run()
    app.button(key="enable-quick_note").click().run()
    assert not app.exception
    assert fetch_one("SELECT enabled FROM skill_state WHERE name = 'quick_note'")["enabled"] == 1
    app.button(key="disable-quick_note").click().run()
    assert fetch_one("SELECT enabled FROM skill_state WHERE name = 'quick_note'")["enabled"] == 0


def test_request_text_is_never_rendered_as_markdown(app):
    hostile = "![x](https://example.com/track.png)"
    create_approval("skill.demo.go", json.dumps({"params": {"body": hostile}}), "HIGH")
    open_page(app, "approvals")
    assert hostile in texts(app)
    assert all(hostile not in item.value for item in app.markdown)


def test_unknown_action_tells_the_owner_to_read_the_raw_request():
    title, effects = ui.describe_approval("mystery", "not json")
    assert title == "mystery"
    assert "ข้อมูลดิบ" in effects[0]


def test_restore_result_does_not_claim_the_program_opened():
    ok, message = ui.summarize_restore_result(
        {"ok": True, "results": [{"name": "Notepad.exe", "status": "launched", "reason": ""}]}
    )
    assert ok is True
    assert "กรุณาตรวจ" in message


def test_gaming_request_shows_due_tasks_and_the_openclaw_stop():
    _title, effects = ui.describe_approval("gaming_mode", json.dumps({
        "close": [],
        "openclaw": {"command": "x", "port": 1},
        "due_soon": [{"description": "ส่งรายงาน", "due_at": "2026-12-25T18:00:00"}],
    }))
    assert "ส่งรายงาน (ส่ง 2026-12-25 18:00)" in effects[0]
    assert "หยุด OpenClaw" in effects[1]
