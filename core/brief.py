# สร้างสรุปงานประจำเช้าจากข้อมูลในเครื่อง โดยไม่ใช้ AI
"""Rule-based summary of open work."""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from core.classroom import status
from core.db import DEFAULT_DB_PATH
from core.tasks import open_tasks

MAX_ITEMS = 5
MAX_TITLE = 100


def _section(title: str, tasks: list[Any], time_format: str) -> list[str]:
    if not tasks:
        return []
    lines = [f"{title} {len(tasks)} งาน"]
    for task in tasks[:MAX_ITEMS]:
        due = datetime.fromisoformat(task["due_at"]).strftime(time_format)
        lines.append(f"- {due} {task['description'][:MAX_TITLE]}")
    if len(tasks) > MAX_ITEMS:
        lines.append(f"- และอีก {len(tasks) - MAX_ITEMS} งาน")
    return lines


def build_brief(now: datetime, db_path: str | Path = DEFAULT_DB_PATH) -> str:
    tasks = open_tasks(db_path)
    dated = [task for task in tasks if task["due_at"]]
    moment, today = now.isoformat(), now.date().isoformat()
    week = (now.date() + timedelta(days=7)).isoformat()
    lines = _section(
        "ส่งวันนี้", [task for task in dated if task["due_at"] > moment and task["due_at"][:10] == today], "%H:%M"
    )
    lines += _section("เลยกำหนด", [task for task in dated if task["due_at"] <= moment], "%d/%m")
    lines += _section(
        "ส่งใน 7 วัน", [task for task in dated if today < task["due_at"][:10] <= week], "%d/%m %H:%M"
    )
    if not lines:
        lines = ["ไม่มีงานที่ต้องส่งใน 7 วัน"]
    if undated := len(tasks) - len(dated):
        lines.append(f"ไม่มีกำหนดส่ง {undated} งาน")
    # Without this line, missing work would look like no work.
    if problem := status(db_path, now)["problem"]:
        lines.append(f"ระวัง: {problem}")
    return "\n".join(lines)
