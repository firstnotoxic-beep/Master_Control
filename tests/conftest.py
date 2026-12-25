# กันไม่ให้เทสอ่าน .env จริงหรือออกอินเทอร์เน็ตไปหา Google
import pytest


@pytest.fixture(autouse=True)
def isolated_google_settings(tmp_path, monkeypatch):
    env_path = tmp_path / "google.env"
    monkeypatch.setattr("core.classroom.ENV_PATH", env_path)
    return env_path
