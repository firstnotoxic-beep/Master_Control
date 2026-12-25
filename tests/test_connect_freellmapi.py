# ทดสอบการต่อ OpenClaw กับ FreeLLMAPI โดยไม่ใช้เครือข่ายหรือโปรแกรมจริง
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

SPEC = importlib.util.spec_from_file_location(
    "connect_freellmapi", Path(__file__).resolve().parents[1] / "scripts" / "connect_freellmapi.py"
)
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)

KEY = "freellmapi-secret-value"
OLD = {
    "agents": {"defaults": {"modelPolicy": {"allow": ["ollama/local"]}}},
    "tools": {"alsoAllow": ["run_command"], "deny": ["group:runtime", "group:fs"]},
}


@pytest.fixture
def service(monkeypatch):
    calls = []

    def get(session, url, **options):
        assert session.trust_env is False
        calls.append((url, options))
        return SimpleNamespace(status_code=200)

    monkeypatch.setattr(setup.requests.Session, "get", get)
    return calls


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "openclaw.json"
    path.write_text(json.dumps(OLD), encoding="utf-8")
    return path


def _fake_run(monkeypatch, failing=None):
    calls = []

    def run(arguments, **options):
        calls.append((arguments, options))
        return SimpleNamespace(returncode=int(arguments[1:3] == failing), stdout="มี 2 งาน\n")

    monkeypatch.setattr(setup.subprocess, "run", run)
    return calls


def test_patch_keeps_old_limits_and_adds_only_what_is_needed():
    patch = setup.build_patch(OLD, 3001)
    assert patch["agents"]["defaults"]["modelPolicy"]["allow"] == ["ollama/local", "freellmapi/auto"]
    assert patch["tools"]["deny"] == ["group:runtime", "group:fs", "gateway"]
    assert "alsoAllow" not in patch["tools"]
    assert patch["models"]["providers"]["freellmapi"]["baseUrl"] == "http://127.0.0.1:3001/v1"


def test_open_model_policy_is_not_narrowed():
    assert "modelPolicy" not in setup.build_patch({}, 3001)["agents"]["defaults"]


def test_connect_backs_up_and_never_puts_the_key_in_arguments_or_output(
    monkeypatch, capsys, service, config, tmp_path
):
    calls = _fake_run(monkeypatch)
    assert setup.connect("openclaw", 3001, KEY, config) == "มี 2 งาน"
    backups = list(tmp_path.glob("openclaw.json.pre-freellmapi-*"))
    assert [json.loads(path.read_text(encoding="utf-8")) for path in backups] == [OLD]
    assert all(KEY not in " ".join(arguments) for arguments, _ in calls)
    assert KEY not in capsys.readouterr().out
    assert calls[0][1]["input"] == KEY + "\n"
    assert not any(options.get("shell") for _, options in calls)
    assert service[0][1]["allow_redirects"] is False


@pytest.mark.parametrize("status", [401, 302, 500])
def test_rejected_key_changes_nothing(monkeypatch, config, tmp_path, status):
    monkeypatch.setattr(setup.requests.Session, "get", lambda *a, **k: SimpleNamespace(status_code=status))
    calls = _fake_run(monkeypatch)
    with pytest.raises(setup.SetupError) as error:
        setup.connect("openclaw", 3001, KEY, config)
    assert KEY not in str(error.value)
    assert not calls
    assert list(tmp_path.iterdir()) == [config]


def test_failed_key_save_stops_before_the_model_changes(monkeypatch, service, config):
    calls = _fake_run(monkeypatch, failing=["models", "auth"])
    with pytest.raises(setup.SetupError):
        setup.connect("openclaw", 3001, KEY, config)
    assert len(calls) == 1


def test_empty_key_cancels(monkeypatch, capsys):
    monkeypatch.setattr(setup.sys, "argv", ["connect"])
    monkeypatch.setattr(setup.shutil, "which", lambda name: "openclaw")
    monkeypatch.setattr(setup.getpass, "getpass", lambda prompt: "")
    assert setup.main() == 0
    assert "ยกเลิกแล้ว" in capsys.readouterr().out
