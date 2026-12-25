# หน้าแรก: คำสั่ง คำขอรออนุมัติ การเตือน และงานที่ยังไม่เสร็จ
from __future__ import annotations

import streamlit as st

from app.ui import ALERT_TITLES, LEVEL_LABELS, label, set_flash
from core.alerts import AlertEngine, acknowledge_alert, snooze_alert
from core.approval import pending
from core.commands import handle_command
from core.db import DEFAULT_DB_PATH, fetch_all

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
tasks = fetch_all(
    """
    SELECT description, due_at FROM tasks
    WHERE status NOT IN ('completed', 'done')
    ORDER BY due_at IS NULL, due_at, id DESC
    """,
    db_path=DEFAULT_DB_PATH,
)
if tasks:
    st.dataframe(
        [
            {
                "งาน": task["description"],
                # Deadlines are stored in local time, unlike created_at.
                "กำหนดส่ง": (task["due_at"] or "ไม่มีกำหนด").replace("T", " "),
            }
            for task in tasks
        ],
        hide_index=True,
        width="stretch",
    )
else:
    st.caption("ไม่มีงานค้าง")

with st.form("task-form", clear_on_submit=True, border=False):
    input_col, button_col = st.columns([4, 1], vertical_alignment="bottom")
    description = input_col.text_input("งานใหม่", placeholder="เช่น ทำการบ้านฟิสิกส์")
    if button_col.form_submit_button("เพิ่มงาน", width="stretch") and description.strip():
        result = handle_command(f"add task {description.strip()}", DEFAULT_DB_PATH)
        set_flash(result["ok"], result["message"])
        st.rerun()

st.subheader("การเตือน")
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
