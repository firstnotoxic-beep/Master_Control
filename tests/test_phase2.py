# ทดสอบ telemetry และ mode engine ด้วยโปรเซสจำลองเท่านั้น ไม่ปิดโปรเซสจริง
from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

import psutil
import pytest

from core.approval import approve, create_approval
from core.db import execute, fetch_one, init_db
from core.modes import ModeConfigError, apply_mode, plan_mode, restore_mode
from core.telemetry import _gpu_info


def write_config(tmp_path, closeable="Notepad.exe", protected="Discord.exe"):
    config = tmp_path / "modes.toml"
    config.write_text(
        f"""
[protected]
processes = ["{protected}"]

[modes.gaming]
closeable = ["{closeable}"]
keep = []

[modes.focus]
closeable = []
keep = []
""",
        encoding="utf-8",
    )
    return config


def fake_process(name, pid=10, username=None, rss=1024):
    return SimpleNamespace(
        pid=pid,
        info={
            "name": name,
            "pid": pid,
            "username": username or psutil.Process().username(),
            "memory_info": SimpleNamespace(rss=rss),
        },
    )


def approved_plan(db_path, close):
    plan = {"mode": "gaming", "approval_id": 1, "protected": [], "close": close}
    approval_id = create_approval("gaming_mode", json.dumps(plan), "MEDIUM", db_path)
    assert approval_id == 1
    approve(approval_id, db_path=db_path)
    return plan


@pytest.mark.parametrize(
    ("owner", "current", "closes"),
    [
        ("KATANA\\Owner", "KATANA\\owner", True),
        ("KATANA\\Other", "KATANA\\Owner", False),
        ("OTHERPC\\Owner", "KATANA\\Owner", False),
        (None, "KATANA\\Owner", False),
        ("KATANA\\Owner", None, False),
    ],
)
def test_plan_only_closes_processes_of_the_same_windows_user(
    tmp_path, monkeypatch, owner, current, closes
):
    process = fake_process("Notepad.exe")
    process.info["username"] = owner
    monkeypatch.setattr("core.modes._current_username", lambda: current)
    plan = plan_mode("gaming", write_config(tmp_path), lambda _: [process])
    assert bool(plan["close"]) is closes
    if not closes:
        assert plan["skipped"][0]["reason"] == "different_user_or_elevated"


def test_mode_approval_works_once_and_only_for_the_approved_plan(tmp_path):
    db_path = tmp_path / "db.sqlite"
    plan = approved_plan(db_path, [])
    changed = {**plan, "close": [{"name": "Other.exe", "pid": 1}]}
    assert apply_mode(changed, db_path)["ok"] is False
    assert apply_mode(plan, db_path)["ok"] is True
    assert apply_mode(plan, db_path)["ok"] is False
    row = fetch_one("SELECT status FROM action_log WHERE action = 'gaming_mode'", db_path=db_path)
    assert row["status"] == "completed"


def test_protected_wins_and_dry_run_does_not_close(tmp_path):
    process = fake_process("Discord.exe")
    plan = plan_mode(
        "gaming",
        write_config(tmp_path, closeable="Discord.exe", protected="Discord.exe"),
        lambda _: [process],
    )
    assert plan["close"] == []
    assert plan["skipped"][0]["reason"] == "protected"
    assert not hasattr(process, "terminate")


@pytest.mark.parametrize("name", ["Discord", "Discord*.exe", "Discord?.exe"])
def test_closeable_must_be_exact_exe_name(tmp_path, name):
    with pytest.raises(ModeConfigError):
        plan_mode("gaming", write_config(tmp_path, closeable=name), lambda _: [])


def test_apply_without_approval_is_refused(tmp_path):
    result = apply_mode({"mode": "gaming", "close": []}, tmp_path / "db.sqlite")
    assert result["ok"] is False


def test_apply_reports_survivor_without_killing_real_process(tmp_path, monkeypatch):
    class FakeProcess:
        def name(self):
            return "Notepad.exe"

        def terminate(self):
            pass

        def wait(self, timeout):
            raise __import__("psutil").TimeoutExpired(timeout)

        def is_running(self):
            return True

    db_path = tmp_path / "db.sqlite"
    monkeypatch.setattr("core.modes.psutil.Process", lambda pid: FakeProcess())
    plan = approved_plan(db_path, [{"name": "Notepad.exe", "pid": 1, "ram_mb": 1}])
    result = apply_mode(plan, db_path)
    assert result["results"][0]["status"] == "still running"


def approved_restore(db_path, closed):
    init_db(db_path)
    session_id = execute(
        "INSERT INTO mode_sessions (mode_name, closed_processes, status) VALUES (?, ?, ?)",
        ("gaming", json.dumps(closed), "completed"),
        db_path,
    )
    approval_id = create_approval(
        "restore_mode", json.dumps({"session_id": session_id}), "MEDIUM", db_path
    )
    approve(approval_id, db_path=db_path)
    return approval_id


def test_restore_reports_missing_restore_path(tmp_path):
    db_path = tmp_path / "db.sqlite"
    approval_id = approved_restore(db_path, [{"name": "Notepad.exe", "restore_path": None}])
    result = restore_mode(approval_id, db_path)
    assert result["results"][0]["reason"] == "ไม่มี restore_path"


def test_restore_needs_an_approval_and_launches_only_once(tmp_path, monkeypatch):
    db_path = tmp_path / "db.sqlite"
    program = tmp_path / "Notepad.exe"
    program.write_text("", encoding="utf-8")
    launched = []
    monkeypatch.setattr("core.modes.subprocess.Popen", lambda args, shell: launched.append(args))
    approval_id = approved_restore(db_path, [{"name": "Notepad.exe", "restore_path": str(program)}])
    waiting = create_approval("restore_mode", '{"session_id": 1}', "MEDIUM", db_path)
    assert restore_mode(waiting, db_path)["ok"] is False
    assert restore_mode(approval_id, db_path)["ok"] is True
    assert restore_mode(approval_id, db_path)["ok"] is False
    assert launched == [[str(program)]]


def openclaw_config(tmp_path, command):
    config = write_config(tmp_path)
    with config.open("a", encoding="utf-8") as handle:
        handle.write(f"\n[openclaw]\ncommand = {json.dumps(command)}\n")
    return config


def test_gaming_mode_stops_openclaw_and_restore_starts_it(tmp_path, monkeypatch):
    db_path = tmp_path / "db.sqlite"
    command = str(tmp_path / "openclaw.cmd")
    config = openclaw_config(tmp_path, command)
    monkeypatch.setattr("core.modes.is_listening", lambda port: port == 18789)
    calls = []
    monkeypatch.setattr("core.modes.stop_gateway", lambda *args: calls.append(("stop", *args)) or True)
    monkeypatch.setattr("core.modes.start_gateway", lambda *args: calls.append(("start", *args)) or True)

    assert plan_mode("focus", config, lambda _: [])["openclaw"] is None
    plan = plan_mode("gaming", config, lambda _: [])
    assert calls == []
    plan["approval_id"] = 1
    create_approval("gaming_mode", json.dumps(plan), "MEDIUM", db_path)
    approve(1, db_path=db_path)
    assert apply_mode(plan, db_path)["results"] == [{"name": "OpenClaw", "status": "closed"}]

    closed = json.loads(fetch_one("SELECT closed_processes FROM mode_sessions", db_path=db_path)[0])
    result = restore_mode(approved_restore(db_path, closed), db_path)
    assert result["results"][0]["status"] == "running"
    assert calls == [("stop", command, 18789), ("start", command, 18789)]


def test_gaming_mode_ignores_openclaw_when_it_is_not_running(tmp_path, monkeypatch):
    monkeypatch.setattr("core.modes.is_listening", lambda _port: False)
    config = openclaw_config(tmp_path, str(tmp_path / "openclaw.cmd"))
    assert plan_mode("gaming", config, lambda _: [])["openclaw"] is None


@pytest.mark.parametrize("name", ["openclaw.cmd", "evil.exe"])
def test_openclaw_command_must_be_an_absolute_known_program(tmp_path, name):
    command = name if name == "openclaw.cmd" else str(tmp_path / name)
    with pytest.raises(ModeConfigError):
        plan_mode("gaming", openclaw_config(tmp_path, command), lambda _: [])


def test_missing_nvidia_smi_returns_none(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    assert _gpu_info() == {
        "name": None,
        "vram_used_mb": None,
        "vram_total_mb": None,
        "temperature_c": None,
    }


def test_invalid_config_refuses_mode(tmp_path):
    config = write_config(tmp_path)
    config.write_text("[modes.gaming]\ncloseable = [\n", encoding="utf-8")
    with pytest.raises(ModeConfigError):
        plan_mode("gaming", config, lambda _: [])


@pytest.mark.parametrize("key", ['"Notepad.exe"', "Notepad.exe", '"notepad.EXE"'])
def test_restore_path_is_found_with_or_without_quotes(tmp_path, key):
    config = write_config(tmp_path)
    program = tmp_path / "notepad.exe"
    text = config.read_text(encoding="utf-8")
    config.write_text(f"{text}\n[modes.gaming.restore_path]\n{key} = '{program}'\n", encoding="utf-8")
    plan = plan_mode("gaming", config, lambda _: [fake_process("Notepad.exe")])
    assert plan["close"][0]["restore_path"] == str(program)


@pytest.mark.parametrize("line", ["Notepad.exe = 'notepad.exe'", '"Notepad.exe" = 5'])
def test_unusable_restore_path_is_rejected(tmp_path, line):
    config = write_config(tmp_path)
    text = config.read_text(encoding="utf-8")
    config.write_text(f"{text}\n[modes.gaming.restore_path]\n{line}\n", encoding="utf-8")
    with pytest.raises(ModeConfigError):
        plan_mode("gaming", config, lambda _: [])
