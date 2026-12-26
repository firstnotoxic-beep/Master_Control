# เพิ่มงานพร้อมกำหนดส่ง ทำเครื่องหมายว่าเสร็จ เอางานออก และหางานใกล้กำหนด
"""Core tasks. Deadlines are stored as local time without a time zone."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from core.db import DEFAULT_DB_PATH, execute, fetch_all, fetch_one

_DUE = re.compile(r"^(?P<description>.*?)\s+due\s+(?P<due>\d\S*(?:\s+\d\S*)?)$", re.IGNORECASE | re.DOTALL)


def parse_task(text: str, now: datetime) -> tuple[str, str | None]:
    """Split "TEXT due YYYY-MM-DD [HH:MM]"; a date without a time means 23:59."""
    match = _DUE.match(text.strip())
    if match is None:
        return text.strip(), None
    return match["description"].strip(), parse_due(match["due"], now)


def parse_due(text: str, now: datetime) -> str:
    """Read a future local "YYYY-MM-DD [HH:MM]"; a date without a time means 23:59."""
    date_text, _, time_text = " ".join(text.split()).partition(" ")
    try:
        due = datetime.strptime(f"{date_text} {time_text or '23:59'}", "%Y-%m-%d %H:%M")
    except ValueError as error:
        raise ValueError("กำหนดส่งต้องเป็น due YYYY-MM-DD HH:MM") from error
    if due.year >= 2400:
        raise ValueError("กรุณาใช้ปี ค.ศ. เช่น 2026")
    if due <= now:
        raise ValueError("กำหนดส่งนี้ผ่านไปแล้ว")
    return due.isoformat()


def add_task(description: str, due_at: str | None, db_path: str | Path = DEFAULT_DB_PATH) -> int:
    return execute(
        "INSERT INTO tasks (description, due_at) VALUES (?, ?)", (description, due_at), db_path
    )


def complete_task(task_id: int, db_path: str | Path = DEFAULT_DB_PATH) -> str | None:
    """Mark a task done and close its reminders; return its text, or None if not found."""
    return _close_task(task_id, "done", db_path)


def remove_task(task_id: int, db_path: str | Path = DEFAULT_DB_PATH) -> str | None:
    """Take a task off the list like complete_task. The row stays in the database."""
    return _close_task(task_id, "cancelled", db_path)


def _close_task(task_id: int, status: str, db_path: str | Path) -> str | None:
    task = fetch_one("SELECT description FROM tasks WHERE id = ?", (task_id,), db_path)
    if task is None:
        return None
    execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id), db_path)
    execute(
        "UPDATE alert_events SET status = 'acknowledged' WHERE dedupe_key = ? AND status = 'active'",
        (f"deadline:{task_id}",),
        db_path,
    )
    return task["description"]


def open_tasks(db_path: str | Path = DEFAULT_DB_PATH) -> list[Any]:
    return fetch_all(
        """
        SELECT id, description, due_at, link FROM tasks
        WHERE status NOT IN ('completed', 'done', 'cancelled')
        ORDER BY due_at IS NULL, due_at, id DESC
        """,
        db_path=db_path,
    )


def due_soon(now: datetime, hours: int = 24, db_path: str | Path = DEFAULT_DB_PATH) -> list[dict[str, str]]:
    """Return open tasks that are overdue or due within the given hours."""
    limit = (now + timedelta(hours=hours)).isoformat()
    return [
        {"description": task["description"], "due_at": task["due_at"]}
        for task in open_tasks(db_path)
        if task["due_at"] and task["due_at"] <= limit
    ]
