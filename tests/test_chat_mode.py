# ทดสอบ Gaming Mode จากแชต โดยไม่ปิดโปรแกรมจริง
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from core import chat_mode
from core.approval import approve
from core.db import execute, fetch_all, fetch_one, init_db

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "db.sqlite"
    init_db(path)
    monkeypatch.setattr(chat_mode, "is_scheduler_running", lambda _db: True)
    monkeypatch.setattr("core.modes.plan_mode", lambda _name: make_plan(["chrome.exe", "chrome.exe", "Spotify.exe"]))
    return path


@pytest.fixture
def notices(monkeypatch):
    sent = []
    monkeypatch.setattr(chat_mode, "send_notification", lambda title, text, *_args, **_kwargs: sent.append(text))
    return sent


@pytest.fixture
def applied(monkeypatch):
    plans = []

    def fake_apply(plan, _db):
        plans.append(plan)
        return {"ok": True, "results": [
            {"name": "chrome.exe", "status": "closed"}, {"name": "chrome.exe", "status": "still running"},
            {"name": "Spotify.exe", "status": "closed"},
        ]}

    monkeypatch.setattr(chat_mode, "apply_mode", fake_apply)
    return plans


def make_plan(names, openclaw=None):
    return {
        "mode": "gaming", "openclaw": openclaw, "protected": [], "skipped": [],
        "close": [{"name": name, "pid": pid, "ram_mb": 100.0} for pid, name in enumerate(names, 1)],
        "estimated_ram_freed_mb": 100.0 * len(names),
    }


def statuses(db):
    return [row["status"] for row in fetch_all("SELECT status FROM approvals ORDER BY id", db_path=db)]


def test_plan_waits_for_approval_and_lists_every_program(db, applied, notices):
    answer = chat_mode.plan_from_chat(db)
    assert "- chrome.exe x2" in answer["card"] and "- Spotify.exe" in answer["card"]
    assert statuses(db) == ["pending"]
    assert chat_mode.run_approved(db) == 0
    assert applied == []


def test_allowed_plan_reports_a_program_that_did_not_close(db, applied, notices):
    approval_id = chat_mode.plan_from_chat(db)["approval_id"]
    approve(approval_id, chat_mode.ACTOR, db)
    assert chat_mode.run_approved(db) == 1
    assert applied[0]["approval_id"] == approval_id
    assert "chrome.exe: ปิดไม่สำเร็จ" in notices[0] and "Spotify.exe: ปิดแล้ว" in notices[0]


def test_dashboard_approval_is_left_to_the_dashboard(db, applied, notices):
    approve(chat_mode.plan_from_chat(db)["approval_id"], "user", db)
    assert chat_mode.run_approved(db) == 0
    assert applied == []


def test_old_approval_does_not_close_programs_later(db, applied, notices):
    approve(chat_mode.plan_from_chat(db)["approval_id"], chat_mode.ACTOR, db)
    execute("UPDATE approvals SET decided_at = datetime('now', '-6 minutes')", db_path=db)
    assert chat_mode.run_approved(db) == chat_mode.run_approved(db) == 0
    assert applied == []
    assert len(notices) == 1


def test_real_engine_uses_the_approval_once(db, notices, monkeypatch):
    openclaw = {"command": "C:/openclaw.cmd", "port": 1}
    stopped = []
    monkeypatch.setattr("core.modes.plan_mode", lambda _name: make_plan([], openclaw))
    monkeypatch.setattr("core.modes.stop_gateway", lambda *_args: stopped.append(1) or True)
    approve(chat_mode.plan_from_chat(db)["approval_id"], chat_mode.ACTOR, db)
    assert chat_mode.run_approved(db) == 1
    assert chat_mode.run_approved(db) == 0
    assert stopped == [1]
    assert fetch_one("SELECT COUNT(*) AS n FROM mode_sessions", db_path=db)["n"] == 1


@pytest.mark.parametrize("names", [[], [f"a-very-long-program-name-{n}.exe" for n in range(30)]])
def test_empty_or_too_long_plan_is_cancelled(db, names, monkeypatch):
    monkeypatch.setattr("core.modes.plan_mode", lambda _name: make_plan(names))
    with pytest.raises(ValueError):
        chat_mode.plan_from_chat(db)
    assert statuses(db) == ["cancelled"]


def test_no_request_is_made_while_the_scheduler_is_off(db, monkeypatch):
    monkeypatch.setattr(chat_mode, "is_scheduler_running", lambda _db: False)
    with pytest.raises(ValueError):
        chat_mode.plan_from_chat(db)
    assert statuses(db) == []


def test_command_line_answers_with_ascii_json(db):
    done = subprocess.run(
        [sys.executable, "-m", "core.chat_mode", "approve", "99", "--db", str(db)],
        cwd=ROOT, capture_output=True, timeout=30, check=False,
    )
    assert done.returncode == 1
    assert "error" in json.loads(done.stdout.decode("ascii"))


PLUGIN_TEST = r"""
const cp = require('node:child_process'); const calls = []; let failPlan = false;
cp.execFile = (_file, args, _options, done) => {
  calls.push(args.slice(2).join(' '));
  done(null, JSON.stringify(failPlan ? {error: 'no'} : args[2] === 'plan' ? {approval_id: 7, card: 'LIST'} : {ok: true}));
};
let tool; const hooks = []; const hook = async (e) => { for (const h of hooks) { const r = await h(e); if (r) return r; } };
require(process.argv[1]).register({ pluginConfig: { root: '.' }, registerTool: (t) => { if (t.name === 'gaming_mode') tool = t; }, on: (_n, h) => hooks.push(h) });
(async () => {
  const event = (id) => ({ toolName: 'gaming_mode', toolCallId: id });
  const text = async (id) => (await tool.execute(id)).content[0].text;
  const out = {};
  out.other = await hook({ toolName: 'run_command', toolCallId: 'x' }) === undefined;
  out.noCard = await text('a');
  const card = (await hook(event('a'))).requireApproval;
  out.card = card.description; out.decisions = card.allowedDecisions;
  await card.onResolution('allow-once');
  out.wrongCall = await text('b'); out.right = await text('a'); out.again = await text('a');
  for (const no of ['deny', 'timeout']) { await (await hook(event(no))).requireApproval.onResolution(no); out[no] = await text(no); }
  failPlan = true; out.failed = (await hook(event('z'))).block;
  out.calls = calls; console.log(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_plugin_runs_only_the_call_that_the_owner_allowed():
    done = subprocess.run(
        ["node", "-e", PLUGIN_TEST, str(ROOT / "openclaw_plugin" / "index.js")],
        capture_output=True, timeout=30, check=True,
    )
    out = json.loads(done.stdout)
    assert out["other"] and out["failed"] and out["card"] == "LIST"
    assert out["decisions"] == ["allow-once", "deny"]
    assert out["right"].startswith("Approved")
    for refused in ("noCard", "wrongCall", "again", "deny", "timeout"):
        assert out[refused].startswith("BLOCKED")
    assert out["calls"] == ["plan", "approve 7", "plan", "cancel 7", "plan", "cancel 7", "plan"]
