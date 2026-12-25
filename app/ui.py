# ตัวช่วยของ dashboard: แปลข้อมูลดิบเป็นภาษาไทย และรันงานที่อนุมัติแล้ว
from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import streamlit as st

from core.approval import approve
from core.config_backup import execute_approved_config_restore
from core.db import DEFAULT_DB_PATH
from core.modes import apply_mode, restore_mode
from core.skills import execute_approved_skill

RISK_LABELS = {
    "SAFE": ("ปลอดภัย", "green"),
    "LOW": ("เสี่ยงต่ำ", "green"),
    "MEDIUM": ("เสี่ยงปานกลาง", "orange"),
    "HIGH": ("เสี่ยงสูง", "red"),
    "CRITICAL": ("ห้ามทำ", "red"),
}
STATUS_LABELS = {
    "pending": "ยังไม่เสร็จ",
    "pending_approval": "รออนุมัติ",
    "approved": "อนุมัติแล้ว",
    "cancelled": "ยกเลิก",
    "expired": "หมดอายุ",
    "started": "เริ่มแล้ว",
    "completed": "เสร็จ",
    "done": "เสร็จ",
    "failed": "ล้มเหลว",
    "refused": "ปฏิเสธ",
}
LEVEL_LABELS = {"Normal": "ทั่วไป", "Warning": "เตือน", "Critical": "ด่วน"}
ALERT_TITLES = {"Task deadline warning": "งานใกล้ถึงกำหนดส่ง", "Bedtime reminder": "ถึงเวลาพักผ่อน", "Morning brief": "สรุปเช้านี้", "Urgent message": "ข้อความด่วน"}
CLOSE_LABELS = {
    "closed": "ปิดแล้ว",
    "still running": "ยังทำงานอยู่",
    "access denied": "ไม่มีสิทธิ์ปิด",
    "skipped protected": "ข้าม เพราะอยู่ในรายการป้องกัน",
}
MODE_LABELS = {"gaming": "โหมดเล่นเกม", "focus": "โหมดโฟกัส"}


def label(labels: Mapping[str, str], value: Any) -> str:
    """Translate a known value; show an unknown one unchanged instead of hiding it."""
    return labels.get(str(value), str(value))


def local_time(value: str | None) -> str:
    """Show SQLite's UTC timestamps in this computer's time zone."""
    if not value:
        return "-"
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return value
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone().strftime("%d/%m/%Y %H:%M")


def risk_badge(risk: str) -> None:
    text, color = RISK_LABELS.get(risk, (risk, "red"))
    st.badge(text, color=color)


def _parse_details(details: str) -> dict[str, Any]:
    try:
        parsed = json.loads(details)
    except (TypeError, json.JSONDecodeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def describe_approval(action: str, details: str) -> tuple[str, list[str]]:
    """Return a Thai title and the concrete effects of a pending request."""
    data = _parse_details(details)
    if action in {"gaming_mode", "focus_mode"}:
        title = f"เปิด{MODE_LABELS[action.removesuffix('_mode')]}"
        close = data.get("close", [])
        lines = [
            f"มีงานใกล้กำหนด: {item['description']} (ส่ง {item['due_at'][:16].replace('T', ' ')})"
            for item in data.get("due_soon", [])
        ]
        if data.get("openclaw"):
            lines.append("หยุด OpenClaw: คุยกับ AI และสั่งงานจากมือถือไม่ได้จนกว่าจะเปิดคืน")
        if not close:
            return title, [*lines, "ไม่พบโปรแกรมที่จะปิด"]
        lines += [f"ปิด {item['name']} (PID {item['pid']})" for item in close]
        lines.append("งานที่ยังไม่บันทึกในโปรแกรมเหล่านี้อาจหาย")
        missing = sorted({item["name"] for item in close if not item.get("restore_path")})
        if missing:
            lines.append(f"เปิดคืนอัตโนมัติไม่ได้: {', '.join(missing)}")
        return title, lines
    if action == "restore_mode":
        return "เปิดโปรแกรมที่ปิดไปคืน", [f"จากการเปลี่ยนโหมดครั้งที่ {data.get('session_id', '?')}"]
    if action == "config_restore":
        return "กู้คืนการตั้งค่า", [
            f"ใช้ไฟล์สำรอง {data.get('backup_name', '?')}",
            "เขียนทับการตั้งค่าปัจจุบัน โดยสำรองของเดิมไว้ก่อน",
        ]
    if action.startswith("skill."):
        params = data.get("params", {})
        lines = [f"{key}: {value}" for key, value in params.items()] or ["ไม่มีข้อมูลเพิ่มเติม"]
        return f"ให้ Skill ทำงาน: {action.removeprefix('skill.')}", lines
    return action, ["ไม่มีคำอธิบายสำหรับงานนี้ กรุณาอ่านข้อมูลดิบก่อนอนุมัติ"]


def summarize_mode_result(result: dict[str, Any]) -> tuple[bool, str]:
    if not result.get("ok"):
        return False, str(result.get("message", "เปลี่ยนโหมดไม่สำเร็จ"))
    items = result["results"]
    if not items:
        return True, "ไม่มีโปรแกรมที่ต้องปิด"
    lines = [f"{item['name']}: {label(CLOSE_LABELS, item['status'])}" for item in items]
    return all(item["status"] == "closed" for item in items), "\n".join(lines)


def summarize_restore_result(result: dict[str, Any]) -> tuple[bool, str]:
    if not result.get("ok"):
        return False, str(result.get("message", "เปิดคืนไม่สำเร็จ"))
    items = result["results"]
    if not items:
        return True, "ไม่มีโปรแกรมที่ต้องเปิดคืน"
    texts = {"launched": "สั่งเปิดแล้ว กรุณาตรวจว่าเปิดขึ้นจริง", "running": "เปิดแล้ว"}
    lines = [
        f"{item['name']}: " + texts.get(item["status"], f"เปิดไม่ได้ ({item.get('reason', '')})")
        for item in items
    ]
    return all(item["status"] in texts for item in items), "\n".join(lines)


def approve_and_run(item: Mapping[str, Any]) -> tuple[bool, str]:
    """Record the owner's approval, then hand the action to its core executor."""
    try:
        approve(item["id"], db_path=DEFAULT_DB_PATH)
    except ValueError as error:
        return False, str(error)
    action = item["action"]
    if action in {"gaming_mode", "focus_mode"}:
        return summarize_mode_result(apply_mode(json.loads(item["details"]), DEFAULT_DB_PATH))
    if action == "restore_mode":
        return summarize_restore_result(restore_mode(item["id"], DEFAULT_DB_PATH))
    if action == "config_restore":
        result = execute_approved_config_restore(item["id"], DEFAULT_DB_PATH)
    elif action.startswith("skill."):
        result = execute_approved_skill(item["id"], DEFAULT_DB_PATH)
    else:
        return True, "บันทึกการอนุมัติแล้ว งานนี้ไม่มีขั้นตอนให้รัน"
    return bool(result["ok"]), str(result["message"])


def set_flash(ok: bool, message: str) -> None:
    """Keep a result visible after st.rerun()."""
    st.session_state["flash"] = (ok, message)


def show_flash() -> None:
    if "flash" not in st.session_state:
        return
    ok, message = st.session_state.pop("flash")
    with st.container(border=True):
        if ok:
            st.badge("สำเร็จ", icon=":material/check:", color="green")
        else:
            st.badge("ไม่สำเร็จ", icon=":material/error:", color="red")
        # Plain text: results may contain untrusted Markdown.
        st.text(message)
