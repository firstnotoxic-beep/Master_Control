# ทดสอบตัวเชื่อม MCP ว่าแก้ได้เฉพาะงาน และไม่ส่งข้อมูลส่วนตัวเกินจำเป็น
import json
import sqlite3
from io import BytesIO
from pathlib import Path

import pytest

from core import mcp_server
from core.approval import create_approval
from core.db import execute, fetch_all, init_db
from core.permissions import ACTION_RISK, RiskLevel


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "ข้อมูล test #1.db"
    init_db(path)
    return path


def rpc(db, method, **params):
    message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    return mcp_server.handle_message(message, db)


def call(db, name, **arguments):
    result = rpc(db, "tools/call", name=name, arguments=arguments)["result"]
    assert result["isError"] is False, result
    return json.loads(result["content"][0]["text"])


def refused(db, name, **arguments):
    result = rpc(db, "tools/call", name=name, arguments=arguments)["result"]
    assert result["isError"] is True
    return result["content"][0]["text"]


def rows(db, sql):
    return [tuple(row) for row in fetch_all(sql, db_path=db)]


def test_only_task_and_reminder_tools_can_write(db):
    tools = {tool["name"]: tool for tool in rpc(db, "tools/list")["result"]["tools"]}
    assert {name for name, tool in tools.items() if tool["annotations"]["readOnlyHint"]} == {
        "list_open_tasks", "list_reminders", "list_active_alerts", "list_pending_approvals", "get_machine_status",
    }
    assert {name for name, tool in tools.items() if not tool["annotations"]["readOnlyHint"]} == {
        "add_task", "complete_task", "remove_task", "add_reminder", "cancel_reminder",
    }
    assert all(tool["inputSchema"]["additionalProperties"] is False for tool in tools.values())


def test_added_task_is_saved_logged_and_not_duplicated(db):
    task = {"description": "ส่งการบ้าน\nบท 4", "due_local_time": "2099-01-02 20:00"}
    first, second = call(db, "add_task", **task), call(db, "add_task", **task)
    assert (first["added"], second["added"]) == (True, False)
    assert first["id"] == second["id"]
    assert rows(db, "SELECT description, due_at, status FROM tasks") == [
        ("ส่งการบ้าน บท 4", "2099-01-02T20:00:00", "pending")
    ]
    assert rows(db, "SELECT action, details, risk_level, status, actor FROM action_log") == [
        ("add_task", f"#{first['id']} ส่งการบ้าน บท 4", "LOW", "completed", "openclaw")
    ]


def test_task_without_deadline_is_not_duplicated(db):
    assert call(db, "add_task", description="ซื้อสมุด")["due_local_time"] is None
    assert call(db, "add_task", description="ซื้อสมุด")["already_open"] is True


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"description": "  "},
        {"description": "x" * 301},
        {"description": "x", "due_local_time": "พรุ่งนี้"},
        {"description": "x", "due_local_time": "2001-01-01 09:00"},
        {"description": "x", "due_local_time": "2569-12-27 20:00"},
        {"description": "x", "risk": "SAFE"},
        {"description": 5},
    ],
)
def test_bad_task_is_refused_without_a_change(db, arguments):
    refused(db, "add_task", **arguments)
    assert rows(db, "SELECT id FROM tasks") == rows(db, "SELECT id FROM action_log") == []


def test_past_deadline_error_tells_the_model_the_current_time(db):
    error = refused(db, "add_task", description="x", due_local_time="2001-01-01T09:00")
    assert "local time now: 20" in error
    assert "local_time_now" in call(db, "list_open_tasks")


def test_finishing_needs_the_matching_open_task(db):
    first = call(db, "add_task", description="เลข")["id"]
    second = call(db, "add_task", description="ไทย")["id"]
    refused(db, "complete_task", id=first, description="ไทย")
    refused(db, "complete_task", id=99, description="เลข")
    refused(db, "complete_task", id=str(first), description="เลข")
    assert rows(db, "SELECT COUNT(*) FROM tasks WHERE status = 'done'") == [(0,)]

    assert call(db, "complete_task", id=first, description="เลข")["completed"] is True
    assert [task["id"] for task in call(db, "list_open_tasks")["tasks"]] == [second]
    refused(db, "complete_task", id=first, description="เลข")
    assert rows(db, "SELECT details, actor FROM action_log WHERE action = 'done_task'") == [
        (f"#{first} เลข", "openclaw")
    ]


def test_removed_task_leaves_the_list_but_stays_in_the_database(db):
    task_id = call(db, "add_task", description="ส่งบทคัดย่อ")["id"]
    refused(db, "remove_task", id=task_id, description="งานอื่น")
    assert call(db, "remove_task", id=task_id, description="ส่งบทคัดย่อ")["removed"] is True
    assert call(db, "list_open_tasks")["total"] == 0
    assert rows(db, "SELECT description, status FROM tasks") == [("ส่งบทคัดย่อ", "cancelled")]
    assert rows(db, "SELECT details, risk_level, actor FROM action_log WHERE action = 'remove_task'") == [
        (f"#{task_id} ส่งบทคัดย่อ", "LOW", "openclaw")
    ]
    assert call(db, "add_task", description="ส่งบทคัดย่อ")["added"] is True


def test_reminder_is_saved_logged_and_not_duplicated(db):
    reminder = {"text": "กินยา", "remind_local_time": "2099-01-02 20:00"}
    first, second = call(db, "add_reminder", **reminder), call(db, "add_reminder", **reminder)
    assert (first["added"], second["added"], second["id"]) == (True, False, first["id"])
    assert first["remind_local_time"] == "2099-01-02T20:00:00"
    listed = call(db, "list_reminders")
    assert [item["text"] for item in listed["reminders"]] == ["กินยา"]
    assert "local_time_now" in listed
    assert call(db, "list_open_tasks")["total"] == 0

    refused(db, "cancel_reminder", id=first["id"], text="อย่างอื่น")
    assert call(db, "cancel_reminder", id=first["id"], text="กินยา")["cancelled"] is True
    refused(db, "cancel_reminder", id=first["id"], text="กินยา")
    assert call(db, "list_reminders")["reminders"] == []
    assert rows(db, "SELECT action, risk_level, actor FROM action_log") == [
        ("add_reminder", "LOW", "openclaw"), ("cancel_reminder", "LOW", "openclaw"),
    ]


@pytest.mark.parametrize("when", ["", "2099-01-02", "พรุ่งนี้ 20:00", "2001-01-01 09:00", "2099-01-02 25:00"])
def test_reminder_needs_a_clear_future_time(db, when):
    assert "local time now" in refused(db, "add_reminder", text="x", remind_local_time=when)
    assert call(db, "list_reminders")["reminders"] == []


def test_reminder_can_be_added_right_after_an_update_from_the_old_database(db):
    execute("DROP TABLE reminders", db_path=db)
    execute("UPDATE settings SET value = '5' WHERE key = 'schema_version'", db_path=db)
    assert call(db, "add_reminder", text="x", remind_local_time="2099-01-02 20:00")["added"] is True


def test_long_task_can_be_finished_with_the_text_that_was_listed(db):
    execute("INSERT INTO tasks (description) VALUES (?)", ("ก" * 400,), db)
    listed = call(db, "list_open_tasks")["tasks"][0]
    assert call(db, "complete_task", id=listed["id"], description=listed["description"])["completed"]


def test_task_change_stops_if_it_ever_needs_approval(db, monkeypatch):
    monkeypatch.setitem(ACTION_RISK, "add_task", RiskLevel.MEDIUM)
    assert "approval" in refused(db, "add_task", description="x")
    assert rows(db, "SELECT id FROM tasks") == []


def test_connection_cannot_write(db):
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        mcp_server._query(db, "INSERT INTO tasks (description) VALUES ('x') RETURNING id")


def test_missing_database_is_reported_and_not_created(tmp_path):
    missing = tmp_path / "none.db"
    refused(missing, "list_open_tasks")
    refused(missing, "add_task", description="x")
    assert not missing.exists()


def test_tasks_are_sorted_by_deadline_and_skip_finished_ones(db):
    for description, due, status in (
        ("ไม่มีกำหนด", None, "pending"),
        ("ช้า", "2026-12-30T09:00:00", "pending"),
        ("เร็ว", "2026-12-26T09:00:00", "pending"),
        ("เสร็จแล้ว", "2026-12-25T09:00:00", "done"),
    ):
        execute(
            "INSERT INTO tasks (description, due_at, status) VALUES (?, ?, ?)",
            (description, due, status), db,
        )
    result = call(db, "list_open_tasks")
    assert [task["description"] for task in result["tasks"]] == ["เร็ว", "ช้า", "ไม่มีกำหนด"]
    assert result["total"] == 3


def test_private_alert_text_and_approval_details_stay_local(db):
    execute("INSERT INTO alert_rules (id, rule_type, name) VALUES (1, 'vip', 'v')", db_path=db)
    execute(
        "INSERT INTO alert_events (rule_id, dedupe_key, level, title, message, first_seen, event_date)"
        " VALUES (1, 'k', 'Critical', 'from SECRET', 'SECRET text', '2026-12-25', '2026-12-25')",
        db_path=db,
    )
    create_approval("skill.demo.send", '{"body": "SECRET"}', "HIGH", db)
    alerts, approvals = call(db, "list_active_alerts"), call(db, "list_pending_approvals")
    assert len(alerts["alerts"]) == len(approvals["approvals"]) == 1
    assert "SECRET" not in json.dumps([alerts, approvals])


def test_machine_status_leaves_out_program_names(db, monkeypatch):
    monkeypatch.setattr(
        mcp_server, "read_telemetry", lambda limit: {"cpu_percent": 5, "top_processes": ["x.exe"]}
    )
    assert call(db, "get_machine_status") == {"cpu_percent": 5}


@pytest.mark.parametrize(
    ("message", "code"),
    [
        ([], -32600),
        ({"jsonrpc": "2.0", "id": 1, "method": "nope"}, -32601),
        ({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "approve"}}, -32602),
        ({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
          "params": {"name": "list_open_tasks", "arguments": {"sql": "x"}}}, -32602),
        ({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
          "params": {"name": "add_task", "arguments": ["x"]}}, -32602),
    ],
)
def test_bad_requests_are_rejected(db, message, code):
    assert mcp_server.handle_message(message, db)["error"]["code"] == code


def test_stdio_session_survives_bad_json_and_ignores_notifications(db):
    source = BytesIO(
        b'not json\n\n{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
        b'{"jsonrpc":"2.0","id":"a","method":"initialize","params":{"protocolVersion":"2025-06-18"}}\n'
    )
    target = BytesIO()
    mcp_server.serve(source, target, db)
    parse_error, initialized = map(json.loads, target.getvalue().splitlines())
    assert parse_error["error"]["code"] == -32700
    assert initialized["id"] == "a"
    assert initialized["result"]["protocolVersion"] == "2025-06-18"


def test_example_openclaw_config_allows_exactly_our_tools():
    path = Path(__file__).resolve().parents[1] / "config" / "openclaw.example.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    allowed = config["tools"]["gatewayPolicy"]["allow"]
    assert set(allowed) == {f"mastercontrol__{name}" for name in mcp_server.TOOLS | mcp_server.WRITE_TOOLS}
    assert {"group:runtime", "group:fs"} <= set(config["tools"]["deny"])
    assert config["tools"]["exec"]["security"] == "deny"
