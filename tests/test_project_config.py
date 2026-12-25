# ทดสอบว่า dashboard เปิดเฉพาะในเครื่อง และข้อมูลส่วนตัวไม่ถูก commit
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_listens_on_localhost_only():
    config = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert config["server"]["address"] == "127.0.0.1"


def test_personal_data_folder_is_gitignored():
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "data/" in lines
