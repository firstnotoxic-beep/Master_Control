# ทดสอบตัวเชื่อม MCP ว่าอ่านได้อย่างเดียวและไม่ส่งข้อมูลส่วนตัวเกินจำเป็น
import json
import sqlite3
from io import BytesIO
from pathlib import Path

import pytest

from core import mcp_server
from core.approval import create_approval
from core.db import execute, init_db


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "ข้อมูล test #1.db"
    init_db(path)
    return path


def rpc(db, method, **params):
    message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    return mcp_server.handle_message(message, db)


def call(db, name):
    result = rpc(db, "tools/call", name=name)["result"]
    assert result["isError"] is False
    return json.loads(result["content"][0]["text"])


def test_only_the_four_read_tools_are_exposed(db):
    tools = rpc(db, "tools/list")["result"]["tools"]
    assert {tool["name"] for tool in tools} == {
        "list_open_tasks", "list_active_alerts", "list_pending_approvals", "get_machine_status",
    }
    assert all(tool["annotations"]["readOnlyHint"] for tool in tools)


def test_connection_cannot_write(db):
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        mcp_server._query(db, "INSERT INTO tasks (description) VALUES ('x') RETURNING id")


def test_missing_database_is_reported_and_not_created(tmp_path):
    missing = tmp_path / "none.db"
    result = rpc(missing, "tools/call", name="list_open_tasks")["result"]
    assert result["isError"] is True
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
    assert set(allowed) == {f"mastercontrol__{name}" for name in mcp_server.TOOLS}
    assert {"group:runtime", "group:fs"} <= set(config["tools"]["deny"])
    assert config["tools"]["exec"]["security"] == "deny"
