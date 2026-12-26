# หน้าแรก: คำสั่ง คำขอรออนุมัติ การเตือน และงานที่ยังไม่เสร็จ
from __future__ import annotations

from datetime import datetime, time

import streamlit as st

from app.ui import ALERT_TITLES, LEVEL_LABELS, label, set_flash
from core.alerts import AlertEngine, acknowledge_alert, snooze_alert
from core.approval import pending
from core.classroom import is_connected, status, sync
from core.commands import handle_command
from core.db import DEFAULT_DB_PATH
from core.message_watch import problem
from core.scheduler_lock import is_scheduler_running
from core.tasks import open_tasks

st.title("วันนี้")

with st.form("command-form", clear_on_submit=True, border=False):
    input_col, button_col = st.columns([4, 1], vertical_alignment="bottom")
    command = input_col.text_input("สั่งงาน", placeholder="เช่น gaming mode หรือ help")
    if button_col.form_submit_button("ส่งคำสั่ง", type="primary", width="stretch") and command.strip():
        result = handle_command(command, DEFAULT_DB_PATH)
        set_flash(result["ok"], result["message"])
        st.rerun()

waiting = pending(DEFAULT_DB_PATH)
if waiting:
    with st.container(border=True):
        st.markdown(f"**มี {len(waiting)} คำขอรอคุณตัดสินใจ**")
        st.page_link("views/approvals.py", label="ไปหน้าอนุมัติ", icon=":material/fact_check:")

st.subheader("งานที่ยังไม่เสร็จ")
if is_connected():
    classroom = status(DEFAULT_DB_PATH)
    last_sync = (classroom["last_sync"] or "ยังไม่เคย").replace("T", " ")[:16]
    sync_col, button_col = st.columns([4, 1], vertical_alignment="center")
    sync_col.caption(f"ซิงก์ Classroom ล่าสุด: {last_sync}")
    if button_col.button("ซิงก์ตอนนี้", width="stretch"):
        with st.spinner("กำลังอ่าน Classroom"):
            result = sync(DEFAULT_DB_PATH)
        set_flash(result["ok"], result["message"])
        st.rerun()
    if classroom["problem"]:
        st.warning(classroom["problem"])
tasks = open_tasks(DEFAULT_DB_PATH)
if not tasks:
    st.caption("ไม่มีงานค้าง")
now = datetime.now()
for task in tasks:
    with st.container(border=True):
        text_col, done_col = st.columns([4, 1], vertical_alignment="center")
        text_col.text(task["description"])
        # Deadlines are stored in local time, unlike created_at.
        due_at = task["due_at"]
        overdue = bool(due_at) and due_at <= now.isoformat()
        due_text = f"ส่ง {due_at[:16].replace('T', ' ')}" if due_at else "ไม่มีกำหนด"
        text_col.caption(due_text + (" (เลยกำหนดแล้ว)" if overdue else ""))
        if task["link"]:
            text_col.link_button("เปิดใน Classroom", task["link"], type="tertiary")
        if done_col.button("เสร็จแล้ว", key=f"done-{task['id']}", width="stretch"):
            result = handle_command(f"done task {task['id']}", DEFAULT_DB_PATH)
            set_flash(result["ok"], result["message"])
            st.rerun()

with st.form("task-form", clear_on_submit=True, border=False):
    description = st.text_input("งานใหม่", placeholder="เช่น ทำการบ้านฟิสิกส์")
    date_col, time_col, button_col = st.columns(3, vertical_alignment="bottom")
    due_date = date_col.date_input("วันส่ง (ไม่ใส่ก็ได้)", value=None, format="DD/MM/YYYY")
    due_time = time_col.time_input("เวลาส่ง", value=time(23, 59))
    if button_col.form_submit_button("เพิ่มงาน", width="stretch") and description.strip():
        due = f" due {due_date.isoformat()} {due_time:%H:%M}" if due_date else ""
        result = handle_command(f"add task {description.strip()}{due}", DEFAULT_DB_PATH)
        set_flash(result["ok"], result["message"])
        st.rerun()

st.subheader("การเตือน")
if not is_scheduler_running(DEFAULT_DB_PATH):
    st.warning("ตัวเตือนยังไม่ทำงาน จึงจะไม่มีการเตือนกำหนดส่ง เปิดด้วยคำสั่ง python -m core.scheduler หรือให้เริ่มพร้อม Windows ด้วย python -m core.startup on")
if message_problem := problem(DEFAULT_DB_PATH):
    st.warning(f"อ่านข้อความด่วนไม่ได้: {message_problem}")
alerts = AlertEngine(DEFAULT_DB_PATH).active_events()
if not alerts:
    st.caption("ไม่มีการเตือนที่ค้างอยู่")
for alert in alerts:
    with st.container(border=True):
        st.badge(
            label(LEVEL_LABELS, alert["level"]),
            color={"Critical": "red", "Warning": "orange"}.get(alert["level"], "gray"),
        )
        st.text(label(ALERT_TITLES, alert["title"]))
        st.text(alert["message"])
        ack_col, minutes_col, snooze_col = st.columns(3, vertical_alignment="bottom")
        if ack_col.button("รับทราบ", key=f"ack-{alert['id']}", width="stretch"):
            acknowledge_alert(alert["id"], DEFAULT_DB_PATH)
            st.rerun()
        minutes = minutes_col.selectbox(
            "เลื่อนไปอีก",
            [15, 30, 60],
            format_func=lambda value: f"{value} นาที",
            key=f"snooze-minutes-{alert['id']}",
        )
        if snooze_col.button("เลื่อนเตือน", key=f"snooze-{alert['id']}", width="stretch"):
            snooze_alert(alert["id"], minutes, DEFAULT_DB_PATH)
            st.rerun()
