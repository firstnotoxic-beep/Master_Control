# เตือนครั้งเดียวตามเวลาที่เจ้าของกำหนด แยกจากกำหนดส่งงาน
"""One-time reminders. Times are stored as local time without a time zone."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from core.db import DEFAULT_DB_PATH, execute, fetch_all, fetch_one
from core.tasks import parse_due

_TIME = re.compile(r"\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}")


def parse_remind_at(text: str, now: datetime) -> str:
    """Read a future local "YYYY-MM-DD HH:MM". Unlike a deadline, the time is required."""
    value = " ".join(text.replace("T", " ").split())
    if not _TIME.fullmatch(value):
        raise ValueError("เวลาเตือนต้องเป็น YYYY-MM-DD HH:MM")
    return parse_due(value, now)


def add_reminder(text: str, remind_at: str, db_path: str | Path = DEFAULT_DB_PATH) -> int:
    return execute("INSERT INTO reminders (text, remind_at) VALUES (?, ?)", (text, remind_at), db_path)


def waiting_reminders(db_path: str | Path = DEFAULT_DB_PATH) -> list[Any]:
    return fetch_all(
        "SELECT id, text, remind_at FROM reminders WHERE status = 'waiting' ORDER BY remind_at, id",
        db_path=db_path,
    )


def cancel_reminder(reminder_id: int, db_path: str | Path = DEFAULT_DB_PATH) -> str | None:
    """Stop a reminder that has not been sent; return its text, or None if there is none."""
    row = fetch_one(
        "SELECT text FROM reminders WHERE id = ? AND status = 'waiting'", (reminder_id,), db_path
    )
    if row is None:
        return None
    execute("UPDATE reminders SET status = 'cancelled' WHERE id = ?", (reminder_id,), db_path)
    return row["text"]


def mark_sent(reminder_id: int, db_path: str | Path = DEFAULT_DB_PATH) -> None:
    execute("UPDATE reminders SET status = 'sent' WHERE id = ?", (reminder_id,), db_path)
