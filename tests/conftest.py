# กันไม่ให้เทสอ่าน .env จริง ออกอินเทอร์เน็ตไปหา Google หรือส่งข้อความจริง
import pytest


@pytest.fixture(autouse=True)
def isolated_google_settings(tmp_path, monkeypatch):
    env_path = tmp_path / "google.env"
    monkeypatch.setattr("core.classroom.ENV_PATH", env_path)
    return env_path


@pytest.fixture(autouse=True)
def no_real_phone_channels(monkeypatch):
    # The owner's .env is already loaded when the tests run on the owner's PC.
    for name in ("DISCORD_WEBHOOK_URL", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        monkeypatch.delenv(name, raising=False)
