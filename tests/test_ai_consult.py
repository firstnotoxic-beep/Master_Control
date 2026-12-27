# ทดสอบการถาม AI ตัวอื่น ด้วยโปรแกรมจำลอง ไม่ส่งข้อความออกเน็ต
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from core import ai_cli, ai_consult
from core.ai_consult import Request, handle, prepare, run_approved, send
from core.db import execute, fetch_all, fetch_one, init_db

ROOT = Path(__file__).resolve().parents[1]
CHAT = "01a2b5a1-3bc2-7bb3-a9f8-c32bf63f6965"


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "db.sqlite"
    init_db(path)
    return path


@pytest.fixture
def other_ai(monkeypatch):
    """Replace the AI programs and the phone channels. Return what they received."""
    seen = {"asked": [], "shown": []}

    def fake_ask(provider, text, chat_id, _folder):
        seen["asked"].append((provider, text, chat_id))
        return CHAT, f"ตอบ {len(seen['asked'])}"

    monkeypatch.setattr(ai_consult, "ask", fake_ask)
    monkeypatch.setattr(ai_consult, "find_program", lambda _provider: "x")
    monkeypatch.setattr(ai_consult, "send_to_phone", lambda title, text, _db: seen["shown"].append((title, text)) or True)
    return seen


def request(message="ควรจัดตารางอ่านหนังสืออย่างไร", **changes):
    return Request(**{"provider": "gpt", "topic": "การอ่านหนังสือ", "message": message, **changes})


def start(db):
    return run_approved(prepare(request(), db)["approval_id"], db)


def test_nothing_is_sent_before_the_owner_allows_it(db, other_ai):
    plan = prepare(request(), db)
    assert plan["approved"] is False
    assert "GPT" in plan["card"] and "OpenAI" in plan["card"] and "ควรจัดตารางอ่านหนังสืออย่างไร" in plan["card"]
    with pytest.raises(ValueError):
        send(request(), db)
    handle({"command": "cancel", "approval_id": plan["approval_id"]}, db)
    with pytest.raises(ValueError):
        run_approved(plan["approval_id"], db)
    assert other_ai["asked"] == other_ai["shown"] == []


def test_first_message_introduces_the_bot_and_the_owner_sees_both_sides(db, other_ai):
    result = start(db)
    _provider, text, chat_id = other_ai["asked"][0]
    assert text.startswith("[MasterControl] ผมมาขอคำปรึกษาเรื่อง การอ่านหนังสือ ผมคือบอตผู้ช่วยส่วนตัว")
    assert chat_id is None
    assert [shown for _title, shown in other_ai["shown"]] == [text, "ตอบ 1"]
    assert (result["answer"], result["messages_left"], result["owner_was_shown"]) == ("ตอบ 1", 9, True)
    assert [row["text"] for row in fetch_all("SELECT text FROM ai_messages ORDER BY id", db_path=db)] == [text, "ตอบ 1"]


def test_one_approval_covers_ten_messages_in_the_same_chat(db, other_ai):
    session_id = start(db)["session_id"]
    follow_up = request("ขอสั้นกว่านี้", session_id=session_id)
    for _ in range(9):
        assert prepare(follow_up, db) == {"approved": True}
        send(follow_up, db)
    assert {chat_id for _p, _t, chat_id in other_ai["asked"][1:]} == {CHAT}
    with pytest.raises(ValueError):
        send(follow_up, db)
    assert len(other_ai["asked"]) == 10
    again = prepare(follow_up, db)
    assert again["approved"] is False and "คุยต่อในแชตเดิม" in again["card"]
    assert run_approved(again["approval_id"], db)["session_id"] == session_id


def test_approval_ends_after_thirty_minutes(db, other_ai):
    session_id = start(db)["session_id"]
    execute("UPDATE ai_sessions SET approved_at = datetime('now', '-31 minutes')", db_path=db)
    follow_up = request(session_id=session_id)
    with pytest.raises(ValueError):
        send(follow_up, db)
    assert prepare(follow_up, db)["approved"] is False


def test_an_approval_for_one_ai_or_unknown_chat_does_not_cover_another(db, other_ai):
    session_id = start(db)["session_id"]
    for wrong in (request(provider="claude", session_id=session_id), request(session_id=99)):
        for step in (prepare, send):
            with pytest.raises(ValueError):
                step(wrong, db)
    assert len(other_ai["asked"]) == 1


def test_an_approval_works_once_and_a_gaming_approval_does_not_count(db, other_ai):
    approval_id = prepare(request(), db)["approval_id"]
    run_approved(approval_id, db)
    execute("UPDATE action_log SET action = 'gaming_mode'", db_path=db)
    execute("UPDATE action_log SET status = 'pending_approval'", db_path=db)
    execute("UPDATE approvals SET status = 'pending'", db_path=db)
    with pytest.raises(ValueError):
        run_approved(approval_id, db)
    assert len(other_ai["asked"]) == 1


@pytest.mark.parametrize("text", [
    "ติดต่อ a.b@example.com", "โทร 081-234-5678", r"ดู C:\Users\someone\a.txt", "ใช้ sk-abcdefghijklmnop", "ผมชื่อ สมชาย ครับ",
])
def test_private_details_are_not_sent(db, other_ai, monkeypatch, text):
    monkeypatch.setenv("AI_PRIVATE_WORDS", "สมชาย, โรงเรียนตัวอย่าง")
    with pytest.raises(ValueError, match="ข้อมูลส่วนตัว"):
        prepare(request(text), db)
    session_id = start(db)["session_id"]
    with pytest.raises(ValueError, match="ข้อมูลส่วนตัว"):
        send(request(text, session_id=session_id), db)
    assert len(other_ai["asked"]) == 1


def test_gemini_card_says_what_else_google_sees(db, other_ai):
    assert "ชื่อบัญชี Windows" in prepare(request(provider="gemini"), db)["card"]
    assert "ชื่อบัญชี Windows" not in prepare(request(), db)["card"]


def test_a_first_message_that_the_card_cannot_show_is_refused(db, other_ai):
    with pytest.raises(ValueError):
        prepare(request("ก" * 600), db)
    assert fetch_one("SELECT COUNT(*) AS n FROM approvals", db_path=db)["n"] == 0


def test_a_failed_answer_is_shown_and_counts_as_failed(db, other_ai, monkeypatch):
    def fail(*_args):
        raise ai_cli.AiError("หมดโควตา")

    monkeypatch.setattr(ai_consult, "ask", fail)
    with pytest.raises(ValueError):
        start(db)
    assert other_ai["shown"][-1] == ("GPT ไม่ตอบ", "หมดโควตา")
    assert fetch_one("SELECT status FROM action_log WHERE action = 'ask_ai'", db_path=db)["status"] == "failed"


def test_command_line_reports_errors_as_ascii_json(db):
    done = subprocess.run(
        [sys.executable, "-m", "core.ai_consult", "--db", str(db)],
        cwd=ROOT, input=b'{"command":"prepare","arguments":{"provider":"other"}}', capture_output=True, timeout=30, check=False,
    )
    assert done.returncode == 1
    assert "provider" in json.loads(done.stdout.decode("ascii"))["error"]


# The programs themselves, replaced by a fake subprocess.


@pytest.fixture
def cli(tmp_path, monkeypatch):
    calls = []
    answers = {"login": (0, "Logged in using ChatGPT\n")}

    def fake_run(command, text, _folder, _extra=None):
        calls.append((command, text))
        return answers["login"] if command[1] == "login" else answers["chat"]

    monkeypatch.setattr(ai_cli, "_run", fake_run)
    monkeypatch.setattr(ai_cli.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(ai_cli.Path, "home", lambda: tmp_path)
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path / "shared"))
    return calls, answers


def events(*items):
    return "WARNING: text\n" + "\n".join(json.dumps(item) for item in items)


def test_gpt_gets_no_tools_and_the_message_is_not_in_the_command(cli, tmp_path):
    calls, answers = cli
    answers["chat"] = (0, events(
        {"type": "thread.started", "thread_id": CHAT},
        {"type": "item.completed", "item": {"type": "error", "message": "note"}},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "สวัสดี"}},
    ))
    assert ai_cli.ask("gpt", "ลับ & calc", None, tmp_path / "chat") == (CHAT, "สวัสดี")
    command, text = calls[-1]
    assert text == "ลับ & calc" and "ลับ" not in " ".join(command)
    assert "--ignore-user-config" in command and command[command.index("--sandbox") + 1] == "read-only"
    for feature in ("shell_tool", "unified_exec", "apps", "plugins", "view_image"):
        assert command[command.index(feature) - 1] == "--disable"
    ai_cli.ask("gpt", "x", CHAT, tmp_path / "chat")
    assert calls[-1][0][-3:] == ["resume", CHAT, "-"]


def test_gpt_is_refused_with_an_api_login_personal_rules_or_a_failure(cli, tmp_path):
    calls, answers = cli
    answers["chat"] = (1, events({"type": "thread.started", "thread_id": CHAT}))
    with pytest.raises(ai_cli.AiError):
        ai_cli.ask("gpt", "x", None, tmp_path / "chat")
    answers["login"] = (0, "Logged in using an API key")
    calls.clear()
    with pytest.raises(ai_cli.AiError):
        ai_cli.ask("gpt", "x", None, tmp_path / "chat")
    assert len(calls) == 1
    (tmp_path / ".codex").mkdir()
    (tmp_path / ".codex" / "AGENTS.md").write_text("private", encoding="utf-8")
    calls.clear()
    with pytest.raises(ai_cli.AiError):
        ai_cli.ask("gpt", "x", None, tmp_path / "chat")
    assert calls == []


@pytest.mark.parametrize(("provider", "field"), [("claude", "result"), ("gemini", "response")])
def test_claude_and_gemini_start_and_continue_only_their_own_chat(cli, tmp_path, provider, field):
    calls, answers = cli
    answers["chat"] = (0, "note\n" + json.dumps({field: "ได้"}))
    chat_id, answer = ai_cli.ask(provider, "x", None, tmp_path / "chat")
    assert answer == "ได้" and calls[-1][0][-2:] == ["--session-id", chat_id]
    ai_cli.ask(provider, "x", chat_id, tmp_path / "chat")
    assert calls[-1][0][-2:] == ["--resume", chat_id]
    with pytest.raises(ai_cli.AiError):
        ai_cli.ask(provider, "x", "latest", tmp_path / "chat")
    answers["chat"] = (0, json.dumps({field: "", "is_error": True}))
    with pytest.raises(ai_cli.AiError):
        ai_cli.ask(provider, "x", None, tmp_path / "chat")


def test_missing_program_is_explained(monkeypatch):
    monkeypatch.setattr(ai_cli.shutil, "which", lambda _name: None)
    with pytest.raises(ai_cli.AiError, match="ยังไม่ได้ติดตั้ง"):
        ai_cli.find_program("claude")


def test_paid_api_keys_are_not_passed_on(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "paid")
    monkeypatch.setenv("KEEP_THIS", "yes")
    code, output = ai_cli._run(
        [sys.executable, "-c", "import os,sys; print(os.getenv('OPENAI_API_KEY'), os.getenv('KEEP_THIS'), len(sys.stdin.buffer.read()))"],
        "ก", tmp_path,
    )
    assert (code, output.split()) == (0, ["None", "yes", "3"])


def test_a_program_that_hangs_is_stopped(monkeypatch, tmp_path):
    monkeypatch.setattr(ai_cli, "TIMEOUT_SECONDS", 0.5)
    with pytest.raises(ai_cli.AiError, match="นานเกินไป"):
        ai_cli._run([sys.executable, "-c", "import time; time.sleep(60)"], "", tmp_path)


PLUGIN_TEST = r"""
const cp = require('node:child_process'); const calls = []; let mode = 'card';
cp.execFile = (_file, args, _options, done) => ({ stdin: { on() {}, end(text) {
  const request = JSON.parse(text); calls.push([args[1], request.command, request.approval_id || request.arguments.message]);
  const plan = { card: { approved: false, approval_id: 7, card: 'CARD' }, active: { approved: true }, bad: { error: 'no' } }[mode];
  done(null, JSON.stringify(request.command === 'prepare' ? plan : { answer: 'A' }));
} } });
let tool; const hooks = [];
require(process.argv[1]).register({ pluginConfig: { root: '.' }, registerTool: (t) => { if (t.name === 'ask_ai') tool = t; }, on: (_n, h) => hooks.push(h) });
const params = { provider: 'gpt', topic: 't', message: 'M' };
const hook = async (id) => { for (const h of hooks) { const r = await h({ toolName: 'ask_ai', toolCallId: id, params }); if (r) return r; } };
const text = async (id) => (await tool.execute(id, params)).content[0].text;
(async () => {
  const out = {}; out.noCheck = await text('a');
  const card = (await hook('a')).requireApproval; out.card = card.description; out.waiting = await text('a');
  const next = (await hook('b')).requireApproval; await next.onResolution('allow-once'); out.allowed = await text('b'); out.again = await text('b');
  await (await hook('c')).requireApproval.onResolution('timeout'); out.timeout = await text('c');
  mode = 'active'; out.pass = await hook('d') === undefined; out.active = await text('d');
  mode = 'bad'; out.bad = (await hook('e')).block; out.calls = calls; console.log(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_plugin_sends_only_after_a_card_or_in_an_approved_chat():
    done = subprocess.run(
        ["node", "-e", PLUGIN_TEST, str(ROOT / "openclaw_plugin" / "index.js")],
        capture_output=True, timeout=30, check=True,
    )
    out = json.loads(done.stdout)
    assert out["card"] == "CARD" and out["pass"] and out["bad"]
    for refused in ("noCheck", "waiting", "again", "timeout"):
        assert out[refused].startswith("BLOCKED")
    assert json.loads(out["allowed"]) == json.loads(out["active"]) == {"answer": "A"}
    assert [call[1:] for call in out["calls"]] == [
        ["prepare", "M"], ["prepare", "M"], ["run", 7], ["prepare", "M"], ["cancel", 7],
        ["prepare", "M"], ["send", "M"], ["prepare", "M"],
    ]
