# ทดสอบ Discord เป็นช่องหลัก Telegram เป็นช่องสำรอง และการส่งซ้ำเมื่อเน็ตหลุด โดยไม่ออกเน็ตจริง
import pytest
import requests

from core import notify
from core.db import execute, fetch_all, init_db

TOKEN = "123:secret-token"
WEBHOOK = "https://discord.com/api/webhooks/1/secret-hook"


class FakeNet:
    """Stand-in for requests.post. Set a service to an exception or a status code."""

    def __init__(self):
        self.result = {"discord": 204, "telegram": 200}
        self.calls = []

    def post(self, url, json, timeout):
        service = "discord" if "discord.com" in url else "telegram"
        self.calls.append((service, json))
        result = self.result[service]
        if isinstance(result, Exception):
            raise result
        response = requests.Response()
        response.status_code, response.url = result, url
        return response

    def services(self):
        return [service for service, _json in self.calls]


@pytest.fixture
def net(monkeypatch):
    fake = FakeNet()
    monkeypatch.setattr(notify.requests, "post", fake.post)
    monkeypatch.setattr(notify, "_send_windows_toast", lambda *_args: None)
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", WEBHOOK)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    return fake


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "db.sqlite"
    init_db(path)
    return path


def statuses(db):
    return [tuple(row) for row in fetch_all("SELECT channel, status FROM notifications ORDER BY id", db_path=db)]


def test_telegram_is_not_used_while_discord_works(net, db):
    result = notify.send_notification("เตือน", "@everyone กินยา", db_path=db)
    assert result == {"windows_toast": "sent", "discord": "sent"}
    assert net.services() == ["discord"]
    assert net.calls[0][1]["allowed_mentions"] == {"parse": []}


@pytest.mark.parametrize("problem", [requests.ConnectionError(), requests.Timeout(), 500, 429, 404])
def test_telegram_takes_over_when_discord_fails(net, db, problem):
    net.result["discord"] = problem
    result = notify.send_notification("เตือน", "กินยา", db_path=db)
    assert (result["discord"], result["telegram"]) == ("failed", "sent")
    assert net.calls[1][1] == {"chat_id": "42", "text": "[Normal] เตือน\nกินยา"}
    assert ("phone", "waiting") not in statuses(db)


def test_offline_messages_are_sent_together_later_and_only_once(net, db):
    net.result = {"discord": requests.ConnectionError(), "telegram": requests.ConnectionError()}
    notify.send_notification("เตือน", "กินยา", db_path=db)
    notify.send_notification("เตือน", "ส่งงาน", db_path=db)
    saved = len(statuses(db))
    assert notify.retry_waiting(db) is False
    assert len(statuses(db)) == saved  # A long outage does not fill the log.

    net.result = {"discord": 204, "telegram": 200}
    net.calls.clear()
    assert notify.retry_waiting(db) is True
    assert notify.retry_waiting(db) is False
    assert net.services() == ["discord"]
    content = net.calls[0][1]["content"]
    assert "ส่งช้า 2 รายการ" in content and "กินยา" in content and "ส่งงาน" in content


def test_wrong_settings_are_not_retried(net, db):
    net.result = {"discord": 404, "telegram": 401}
    notify.send_notification("เตือน", "กินยา", db_path=db)
    assert ("phone", "waiting") not in statuses(db)
    assert notify.retry_waiting(db) is False


def test_old_waiting_messages_are_given_up(net, db):
    execute(
        "INSERT INTO notifications (channel, level, title, message, status, created_at)"
        " VALUES ('phone', 'Normal', 't', 'm', 'waiting', datetime('now', '-13 hours'))",
        db_path=db,
    )
    assert notify.retry_waiting(db) is False
    assert net.calls == []
    assert statuses(db) == [("phone", "failed")]


def test_nothing_waits_when_no_phone_channel_is_set(net, db, monkeypatch):
    for name in ("DISCORD_WEBHOOK_URL", "TELEGRAM_BOT_TOKEN"):
        monkeypatch.delenv(name)
    assert notify.send_notification("t", "m", db_path=db) == {"windows_toast": "sent", "discord": "failed"}
    assert net.calls == []
    assert ("phone", "waiting") not in statuses(db)


def test_long_messages_fit_the_discord_limit(net, db):
    notify.send_notification("สรุป", "ก" * 5000, db_path=db)
    assert len(net.calls[0][1]["content"]) < 2000


def test_secrets_are_not_stored_logged_or_printed(net, db, caplog, capsys):
    net.result = {
        "discord": requests.ConnectionError(f"cannot reach {WEBHOOK}"),
        "telegram": requests.ConnectionError(f"cannot reach https://api.telegram.org/bot{TOKEN}/sendMessage"),
    }
    notify.send_notification("t", "m", db_path=db)
    notify.retry_waiting(db)
    assert notify.main() == 1
    seen = str([tuple(row) for row in fetch_all("SELECT * FROM notifications", db_path=db)])
    assert "secret" not in seen + caplog.text + capsys.readouterr().out


def test_channel_test_uses_both_channels(net, capsys):
    assert notify.main() == 0
    assert net.services() == ["discord", "telegram"]
    net.result["telegram"] = 401
    assert notify.main() == 1
    assert "Telegram: ส่งไม่สำเร็จ (HTTPError 401)" in capsys.readouterr().out
