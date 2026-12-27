# ขอ อนุมัติ และเริ่ม Gaming Mode จากแชต โดยให้ตัวเตือนเป็นผู้ลงมือ
"""Gaming Mode from chat. The OpenClaw plugin runs: python -m core.chat_mode plan|approve|cancel

OpenClaw stops during Gaming Mode, so it cannot run the change itself. The plugin only records the
owner's decision here. The scheduler, a separate program, then applies the approved plan.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from core.approval import approve, cancel
from core.db import DEFAULT_DB_PATH, execute, fetch_all, init_db
from core.modes import ModeConfigError, apply_mode, request_mode
from core.notify import NotificationLevel, send_notification
from core.scheduler_lock import is_scheduler_running

LOGGER = logging.getLogger(__name__)
ACTOR = "owner_chat"
ACTION = "gaming_mode"
MAX_CARD = 500  # OpenClaw cuts approval cards at 512 characters.
START_WITHIN_MINUTES = 5


def describe_plan(plan: dict[str, Any]) -> str:
    """List every program that will close. Raise ValueError if the card cannot show them all."""
    counts = Counter(item["name"] for item in plan["close"])
    lines = [f"จะปิด (คืน RAM ราว {plan['estimated_ram_freed_mb']:.0f} MB):"] if counts else []
    lines += [f"- {name}" + (f" x{count}" if count > 1 else "") for name, count in counts.items()]
    if plan.get("openclaw"):
        lines.append("- OpenClaw: บอตจะไม่ตอบจนกว่าจะเปิดคืนที่คอม")
    if counts:
        lines.append("งานที่ยังไม่บันทึกอาจหาย")
    if due := plan.get("due_soon"):
        lines.append(f"มีงานใกล้หรือเลยกำหนด {len(due)} งาน")
    text = "\n".join(lines)
    if len(text) > MAX_CARD:
        raise ValueError("รายชื่อโปรแกรมยาวเกินการ์ด กรุณาสั่งจาก dashboard")
    return text


def plan_from_chat(db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    init_db(db_path)
    if not is_scheduler_running(db_path):
        raise ValueError("ตัวเตือนของ MasterControl ไม่ทำงาน จึงเริ่ม Gaming Mode จากแชตไม่ได้")
    plan = request_mode("gaming", db_path, "openclaw")
    try:
        if not plan["close"] and not plan["openclaw"]:
            raise ValueError("ไม่มีโปรแกรมที่ต้องปิด")
        return {"approval_id": plan["approval_id"], "card": describe_plan(plan)}
    except ValueError:
        cancel(plan["approval_id"], "system", db_path)
        raise


def run_approved(db_path: str | Path = DEFAULT_DB_PATH) -> int:
    """Apply what the owner just approved in chat. Return how many plans were started."""
    rows = fetch_all(
        """
        SELECT approvals.id, approvals.action_log_id, action_log.details,
               datetime(approvals.decided_at) > datetime('now', ?) AS fresh
        FROM approvals JOIN action_log ON action_log.id = approvals.action_log_id
        WHERE approvals.status = 'approved' AND approvals.decided_by = ?
          AND action_log.status = 'approved' AND action_log.action = ?
        ORDER BY approvals.id
        """,
        (f"-{START_WITHIN_MINUTES} minutes", ACTOR, ACTION),
        db_path,
    )
    started = 0
    for row in rows:
        if not row["fresh"]:
            # The PC slept after the approval. Closing programs now would be a surprise.
            execute("UPDATE action_log SET status = 'expired' WHERE id = ?", (row["action_log_id"],), db_path)
            send_notification("Gaming Mode", "ไม่ได้เริ่ม เพราะคำอนุมัติเก่าเกินไป กรุณาสั่งใหม่", db_path=db_path)
            continue
        result = apply_mode(json.loads(row["details"]), db_path)
        started += bool(result["ok"])
        send_notification("Gaming Mode", _summary(result), NotificationLevel.NORMAL, db_path)
    return started


def _summary(result: dict[str, Any]) -> str:
    if not result["ok"]:
        return f"เริ่มไม่สำเร็จ: {result['message']}"
    # The same program often has many processes; it is closed only if all of them are.
    closed: dict[str, bool] = {}
    for item in result["results"]:
        closed[item["name"]] = closed.get(item["name"], True) and item["status"] == "closed"
    lines = [f"{name}: {'ปิดแล้ว' if done else 'ปิดไม่สำเร็จ'}" for name, done in closed.items()]
    return "\n".join([*lines, "เปิดคืนได้จาก dashboard ที่คอม"])


def main() -> int:
    parser = argparse.ArgumentParser(description="Gaming Mode requests from the OpenClaw plugin")
    parser.add_argument("command", choices=("plan", "approve", "cancel"))
    parser.add_argument("approval_id", type=int, nargs="?")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    args = parser.parse_args()
    try:
        if args.command == "plan":
            answer = plan_from_chat(args.db)
        elif args.approval_id is None:
            parser.error("approval_id is required")
        else:
            decide = approve if args.command == "approve" else cancel
            decide(args.approval_id, ACTOR, args.db)
            answer = {"ok": True}
    except (ModeConfigError, OSError, ValueError) as error:
        answer = {"error": str(error)}
    # ASCII only, so that the Windows code page cannot break the text.
    print(json.dumps(answer))
    return int("error" in answer)


if __name__ == "__main__":
    sys.exit(main())
