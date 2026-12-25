# ทดสอบการเตือนข้อความด่วนด้วยการแจ้งเตือนจำลอง
from datetime import UTC, datetime, timedelta

import pytest

from core import message_watch as watch
from core.alerts import AlertEngine, get_alert_setting
from core.db import DEFAULT_DB_PATH, fetch_all

START = datetime(2026, 12, 25, 5, 0, tzinfo=UTC)


def message(minutes, app="LINE", sender="แม่", text="ด่วน รหัสลับ 1234"):
    return watch.Message(app, sender, text, START + timedelta(minutes=minutes))


@pytest.fixture
def setup(tmp_path, monkeypatch):
    config = tmp_path / "alerts.toml"
    config.write_text(
        '[messages]\nenabled = true\napps = ["LINE"]\n[vip]\nkeywords = ["ด่วน"]\n', encoding="utf-8"
    )
    sent, inbox = [], []
    engine = AlertEngine(
        tmp_path / "db.sqlite", config, lambda: datetime(2026, 12, 25, 23, 30),
        lambda *args: sent.append(args) or {},
    )
    monkeypatch.setattr(watch, "read_messages", lambda: list(inbox))
    return engine, inbox, sent


def test_only_new_urgent_messages_from_chosen_apps_are_announced_once(setup):
    engine, inbox, sent = setup
    inbox.append(message(-5))
    assert watch.poll(engine, START) == 0
    inbox += [message(1), message(2, text="กินข้าวยัง"), message(3, app="LINE Fake"), message(4)]
    assert watch.poll(engine) == 2
    assert watch.poll(engine) == 0
    assert len(sent) == 2
    assert sent[0][1] == "แม่ ส่งข้อความด่วนใน LINE"


def test_message_text_is_never_stored_or_sent(setup):
    engine, inbox, sent = setup
    watch.poll(engine, START)
    inbox.append(message(1))
    watch.poll(engine)
    stored = [tuple(row) for table in ("alert_events", "settings") for row in fetch_all(f"SELECT * FROM {table}", db_path=engine.db_path)]
    assert "1234" not in str(stored) + str(sent)


def test_denied_access_is_reported_and_clears_after_recovery(setup, monkeypatch):
    engine, _inbox, _sent = setup
    watch.poll(engine, START)

    def deny():
        raise PermissionError("no access")

    with monkeypatch.context() as patch:
        patch.setattr(watch, "read_messages", deny)
        assert watch.poll(engine) == 0
    assert get_alert_setting(watch.PROBLEM, engine.db_path) == "no access"
    watch.poll(engine)
    assert get_alert_setting(watch.PROBLEM, engine.db_path) == ""


def test_notifications_are_not_read_unless_enabled(tmp_path, monkeypatch):
    monkeypatch.setattr(watch, "read_messages", lambda: pytest.fail("read"))
    assert watch.poll(AlertEngine(tmp_path / DEFAULT_DB_PATH, tmp_path / "none.toml")) == 0
