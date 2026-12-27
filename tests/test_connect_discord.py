# ทดสอบการต่อ OpenClaw กับ Discord โดยไม่ใช้เครือข่ายหรือโปรแกรมจริง
import json
from types import SimpleNamespace

import pytest

from scripts import connect_discord as setup

TOKEN = "secret-bot-token"
OWNER = "123456789012345678"
OLD = {
    "channels": {"telegram": {"enabled": True}},
    "plugins": {"allow": ["approval-gate", "telegram"]},
}


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "openclaw.json"
    path.write_text(json.dumps(OLD), encoding="utf-8")
    return path


@pytest.fixture
def openclaw(monkeypatch):
    calls = []

    def run(_command, *arguments, stdin="", timeout=180):
        calls.append((arguments, stdin))
        return "OpenClaw 2026.11.34 (abc)" if arguments[0] == "--version" else ""

    monkeypatch.setattr(setup, "run_openclaw", run)
    return calls


def discord_answers(monkeypatch, status, body=None):
    monkeypatch.setattr(
        setup.requests, "get", lambda *_args, **_options: SimpleNamespace(status_code=status, json=lambda: body)
    )


def test_only_the_owner_can_chat_and_approve():
    patch = setup.build_patch(OLD, OWNER)
    discord = patch["channels"]["discord"]
    assert (discord["dmPolicy"], discord["allowFrom"], discord["groupPolicy"]) == ("allowlist", [OWNER], "disabled")
    assert discord["execApprovals"]["approvers"] == [OWNER]
    assert patch["plugins"]["allow"] == ["approval-gate", "telegram", "discord"]
    assert list(patch["channels"]) == ["discord"]  # Telegram is left as it is.
    assert "allow" not in setup.build_patch({}, OWNER)["plugins"]


def test_connect_backs_up_and_keeps_the_token_out_of_commands(config, openclaw):
    config.with_name(".env").write_text("OTHER=1\nDISCORD_BOT_TOKEN=old\n", encoding="utf-8")
    setup.connect("openclaw", TOKEN, OWNER, config)
    assert TOKEN not in str(openclaw)
    assert config.with_name(".env").read_text(encoding="utf-8") == f"OTHER=1\nDISCORD_BOT_TOKEN={TOKEN}\n"
    backup = next(config.parent.glob("openclaw.json.pre-discord-*"))
    assert json.loads(backup.read_text(encoding="utf-8")) == OLD
    assert [" ".join(arguments[:2]) for arguments, _stdin in openclaw] == [
        "--version ", "plugins install", "config patch", "config validate", "gateway restart",
    ]
    assert openclaw[1][0][2] == "npm:@openclaw/discord@2026.11.34"


def test_broken_config_changes_nothing(config, openclaw):
    config.write_text("{broken", encoding="utf-8")
    with pytest.raises(setup.SetupError):
        setup.connect("openclaw", TOKEN, OWNER, config)
    assert openclaw == [] and not config.with_name(".env").exists()


def test_token_check_needs_a_valid_token_and_the_message_switch(monkeypatch):
    discord_answers(monkeypatch, 200, {"name": "MC", "flags": 1 << 19})
    assert setup.check_token(TOKEN) == "MC"
    for status, body in ((200, {"name": "MC", "flags": 0}), (401, None), (500, None)):
        discord_answers(monkeypatch, status, body)
        with pytest.raises(setup.SetupError) as error:
            setup.check_token(TOKEN)
        assert TOKEN not in str(error.value)
