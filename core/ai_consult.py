# ให้บอตไปขอคำปรึกษา AI ตัวอื่น โดยเจ้าของอนุมัติทีละเซสชัน
"""One approval covers one chat with one AI, for at most 10 messages or 30 minutes.

The OpenClaw plugin runs: python -m core.ai_consult, with one JSON request on stdin.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.ai_cli import PROVIDERS, ask, find_program
from core.approval import approve, cancel, claim_approval, create_approval
from core.db import DEFAULT_DB_PATH, execute, fetch_one, get_connection, init_db
from core.notify import send_to_phone
from core.permissions import risk_for_action

ACTION = "ask_ai"
ACTOR = "owner_chat"
MAX_MESSAGES = 10
MAX_MINUTES = 30
MAX_ANSWER = 6000
INTRO = (
    "[MasterControl] ผมมาขอคำปรึกษาเรื่อง {topic} ผมคือบอตผู้ช่วยส่วนตัว "
    "มีหน้าที่ช่วยจัดการงานและคอมพิวเตอร์ของเจ้าของ กรุณาตอบเป็นข้อความเท่านั้น\n\n{message}"
)
PRIVATE = {
    "อีเมล": re.compile(r"[\w.+-]+@[\w-]+\.\w+"),
    "เบอร์โทรหรือเลขยาว": re.compile(r"(?<!\d)(?:\+?\d[ -]?){9,}(?!\d)"),
    "ที่อยู่ไฟล์ในเครื่อง": re.compile(r"[a-z]:[\\/]users[\\/]", re.IGNORECASE),
    "รหัสหรือ key": re.compile(r"\b(?:sk-|AIza|gh[pousr]_|xox[a-z]-)[\w-]{10,}"),
}


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    provider: Literal["gpt", "claude", "gemini"]
    topic: str = Field(min_length=1, max_length=60)
    message: str = Field(min_length=1, max_length=2000)
    session_id: int | None = Field(default=None, gt=0)


def _refuse_private(text: str) -> None:
    found = [name for name, pattern in PRIVATE.items() if pattern.search(text)]
    words = [word.strip() for word in os.getenv("AI_PRIVATE_WORDS", "").split(",")]
    if any(word and word.casefold() in text.casefold() for word in words):
        found.append("คำใน AI_PRIVATE_WORDS")
    if found:
        raise ValueError(f"ไม่ส่ง เพราะมีข้อมูลส่วนตัว: {', '.join(found)}")


def _session(request: Request, db_path: str | Path) -> Any:
    if request.session_id is None:
        return None
    row = fetch_one(
        """
        SELECT *, messages_sent < ? AND datetime(approved_at) > datetime('now', ?) AS active
        FROM ai_sessions WHERE id = ? AND provider = ?
        """,
        (MAX_MESSAGES, f"-{MAX_MINUTES} minutes", request.session_id, request.provider),
        db_path,
    )
    if row is None:
        raise ValueError("ไม่พบแชตนี้ บอตใช้ได้เฉพาะแชตที่เริ่มเองกับ AI ตัวเดิม")
    return row


def prepare(request: Request, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Check a request. Return a card for the owner unless this chat is already approved."""
    init_db(db_path)
    _refuse_private(f"{request.topic}\n{request.message}")
    find_program(request.provider)
    session = _session(request, db_path)
    if session is not None and session["active"]:
        return {"approved": True}
    info = PROVIDERS[request.provider]
    topic = session["topic"] if session is not None else request.topic
    lines = [
        f"{'คุยต่อในแชตเดิม' if session is not None else 'เริ่มแชตใหม่'}กับ {info.label} (ข้อมูลจะไปที่ {info.company})",
        f"เรื่อง: {topic}",
        f"ข้อความแรก: {request.message}",
        f"อนุมัตินี้ใช้ได้ไม่เกิน {MAX_MESSAGES} ข้อความหรือ {MAX_MINUTES} นาที",
    ]
    if info.card_note:
        lines.append(info.card_note)
    card = "\n".join(lines)
    if len(card) > 500:
        # OpenClaw cuts cards at 512 characters, and the owner must see the whole message.
        raise ValueError("ข้อความแรกยาวเกินการ์ดอนุมัติ ให้ย่อเหลือไม่เกิน 250 ตัวอักษร")
    approval_id = create_approval(
        ACTION, request.model_dump_json(), risk_for_action(ACTION).value, db_path, "openclaw"
    )
    return {"approved": False, "approval_id": approval_id, "card": card}


def run_approved(approval_id: int, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Record the owner's Allow, then send exactly the message that was on the card."""
    approve(approval_id, ACTOR, db_path)
    row = fetch_one(
        "SELECT action_log.id, details FROM approvals JOIN action_log ON action_log.id = action_log_id"
        " WHERE approvals.id = ? AND action = ?",
        (approval_id, ACTION),
        db_path,
    )
    if row is None or claim_approval(
        approval_id, ACTION, risk_for_action(ACTION).value, row["details"], row["details"], ACTOR, db_path
    ) is None:
        raise ValueError("คำอนุมัตินี้ใช้ไม่ได้")
    request = Request.model_validate_json(row["details"])
    if request.session_id is None:
        session_id = execute(
            "INSERT INTO ai_sessions (provider, topic, approved_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            (request.provider, request.topic),
            db_path,
        )
        request = request.model_copy(update={"session_id": session_id})
    else:
        execute(
            "UPDATE ai_sessions SET approved_at = CURRENT_TIMESTAMP, messages_sent = 0 WHERE id = ?",
            (request.session_id,),
            db_path,
        )
    status = "failed"
    try:
        result = send(request, db_path)
        status = "completed"
        return result
    finally:
        execute("UPDATE action_log SET status = ? WHERE id = ?", (status, row["id"]), db_path)


def send(request: Request, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Send one message in an approved chat and show the owner both sides."""
    _refuse_private(f"{request.topic}\n{request.message}")
    session = _session(request, db_path)
    if session is None:
        raise ValueError("ต้องขออนุมัติก่อนเริ่มแชต")
    # Count before sending, in one step, so that two calls cannot both take the last message.
    with get_connection(db_path) as connection:
        taken = connection.execute(
            """
            UPDATE ai_sessions SET messages_sent = messages_sent + 1
            WHERE id = ? AND messages_sent < ? AND datetime(approved_at) > datetime('now', ?)
            """,
            (session["id"], MAX_MESSAGES, f"-{MAX_MINUTES} minutes"),
        ).rowcount
    if not taken:
        raise ValueError("ครบจำนวนข้อความหรือหมดเวลาที่อนุมัติแล้ว ต้องขอใหม่")
    label = PROVIDERS[request.provider].label
    text = (
        f"[MasterControl] {request.message}"
        if session["chat_id"]
        else INTRO.format(topic=session["topic"], message=request.message)
    )
    number = session["messages_sent"] + 1
    _show(session["id"], "sent", f"บอตถึง {label} ({number}/{MAX_MESSAGES})", text, db_path)
    try:
        chat_id, answer = ask(
            request.provider, text, session["chat_id"], Path(db_path).resolve().parent / "ai_consult"
        )
    except ValueError as error:
        _show(session["id"], "problem", f"{label} ไม่ตอบ", str(error), db_path)
        raise
    execute("UPDATE ai_sessions SET chat_id = ? WHERE id = ?", (chat_id, session["id"]), db_path)
    seen = _show(session["id"], "received", f"{label} ตอบบอต", answer, db_path)
    return {
        "session_id": session["id"],
        "messages_left": MAX_MESSAGES - number,
        "sent": text,
        "answer": answer[:MAX_ANSWER],
        "answer_was_cut": len(answer) > MAX_ANSWER,
        "owner_was_shown": seen,
    }


def _show(session_id: int, kind: str, title: str, text: str, db_path: str | Path) -> bool:
    execute(
        "INSERT INTO ai_messages (session_id, kind, text) VALUES (?, ?, ?)", (session_id, kind, text), db_path
    )
    return send_to_phone(title, text, db_path)


def handle(request: Any, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    request = request if isinstance(request, dict) else {}
    command = request.get("command")
    if command == "prepare":
        return prepare(Request.model_validate(request.get("arguments")), db_path)
    if command == "send":
        return send(Request.model_validate(request.get("arguments")), db_path)
    approval_id = request.get("approval_id")
    if command not in {"run", "cancel"} or type(approval_id) is not int:
        raise ValueError("invalid request")
    if command == "run":
        return run_approved(approval_id, db_path)
    cancel(approval_id, ACTOR, db_path)
    return {"cancelled": True}


def main() -> int:
    parser = argparse.ArgumentParser(description="Ask another AI; one JSON request on stdin")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    args = parser.parse_args()
    try:
        answer = handle(json.loads(sys.stdin.buffer.read().decode("utf-8")), args.db)
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in error.errors())
        answer = {"error": f"Invalid arguments: {problems}"}
    except (OSError, ValueError, sqlite3.Error) as error:
        answer = {"error": str(error)}
    # ASCII only, so that the Windows code page cannot break the text.
    print(json.dumps(answer))
    return int("error" in answer)


if __name__ == "__main__":
    sys.exit(main())
