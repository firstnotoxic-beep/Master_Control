# ทดสอบคำสั่งหยุดและเปิด OpenClaw โดยไม่รันโปรแกรมจริง
import subprocess
from types import SimpleNamespace

import pytest

from core import openclaw_service as service


@pytest.fixture
def calls(monkeypatch):
    seen = []

    def fake_run(args, **options):
        assert not options.get("shell")
        seen.append(args)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(service.subprocess, "run", fake_run)
    monkeypatch.setattr(service.time, "sleep", lambda _seconds: None)
    return seen


def test_success_is_reported_only_when_the_port_changes(calls, monkeypatch):
    states = iter([True, False])
    monkeypatch.setattr(service, "is_listening", lambda _port: next(states))
    assert service.stop_gateway("openclaw.cmd", 1) is True
    monkeypatch.setattr(service, "is_listening", lambda _port: True)
    assert service.stop_gateway("openclaw.cmd", 1) is False
    assert service.start_gateway("openclaw.cmd", 1) is True
    assert calls[0] == ["openclaw.cmd", "gateway", "stop", "--force"]
    assert calls[-1] == ["openclaw.cmd", "gateway", "start"]


@pytest.mark.parametrize("error", [FileNotFoundError(), subprocess.TimeoutExpired("x", 1)])
def test_command_failure_is_not_reported_as_stopped(calls, monkeypatch, error):
    def fail(*_args, **_options):
        raise error

    monkeypatch.setattr(service.subprocess, "run", fail)
    monkeypatch.setattr(service, "is_listening", lambda _port: True)
    assert service.stop_gateway("openclaw.cmd", 1) is False
