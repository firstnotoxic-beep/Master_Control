# ทดสอบการสร้าง schema และการบันทึกข้อมูลใน SQLite
from core.db import execute, fetch_one, init_db


def test_schema_and_settings(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    execute("INSERT INTO tasks (description) VALUES (?)", ("อ่านหนังสือ",), db_path)
    assert fetch_one(
        "SELECT value FROM settings WHERE key = 'schema_version'", db_path=db_path
    )["value"] == "7"
    assert fetch_one("SELECT description FROM tasks", db_path=db_path)["description"] == "อ่านหนังสือ"


def test_version_4_database_keeps_its_tasks_after_the_upgrade(tmp_path):
    db_path = tmp_path / "old.db"
    init_db(db_path)
    execute("INSERT INTO tasks (description) VALUES ('เดิม')", db_path=db_path)
    execute("DROP INDEX tasks_external_id", db_path=db_path)
    for column in ("external_id", "external_state", "link"):
        execute(f"ALTER TABLE tasks DROP COLUMN {column}", db_path=db_path)
    execute("DROP TABLE reminders", db_path=db_path)
    execute("UPDATE settings SET value = '4' WHERE key = 'schema_version'", db_path=db_path)
    init_db(db_path)
    init_db(db_path)
    row = fetch_one("SELECT description, external_id FROM tasks", db_path=db_path)
    assert tuple(row) == ("เดิม", None)
    assert fetch_one("SELECT COUNT(*) AS n FROM reminders", db_path=db_path)["n"] == 0
