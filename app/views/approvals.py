# หน้าอนุมัติ: แสดงผลกระทบของแต่ละคำขอก่อนให้เจ้าของตัดสินใจ
from __future__ import annotations

import streamlit as st

from app.ui import approve_and_run, describe_approval, local_time, risk_badge, set_flash
from core.approval import APPROVAL_TTL_HOURS, cancel, pending
from core.db import DEFAULT_DB_PATH

st.title("อนุมัติ")
items = pending(DEFAULT_DB_PATH)
if not items:
    st.caption("ไม่มีคำขอรออนุมัติ")
else:
    st.caption(f"คำขอหมดอายุใน {APPROVAL_TTL_HOURS} ชั่วโมง และใช้ได้ครั้งเดียว")

for item in items:
    title, effects = describe_approval(item["action"], item["details"])
    with st.container(border=True):
        risk_badge(item["risk_level"])
        # Plain text: request details may contain untrusted Markdown.
        st.text(title)
        st.text("\n".join(f"• {line}" for line in effects))
        st.caption(f"คำขอ #{item['id']} · {local_time(item['created_at'])}")
        with st.expander("ข้อมูลดิบ"):
            st.text(f"ผู้ขอ: {item['requested_by']}\nงาน: {item['action']}")
            st.code(item["details"], language=None, wrap_lines=True)
        approve_col, cancel_col = st.columns(2)
        if approve_col.button(
            "อนุมัติและเริ่ม", key=f"approve-{item['id']}", type="primary", width="stretch"
        ):
            set_flash(*approve_and_run(item))
            st.rerun()
        if cancel_col.button("ไม่อนุมัติ", key=f"cancel-{item['id']}", width="stretch"):
            try:
                cancel(item["id"], db_path=DEFAULT_DB_PATH)
                set_flash(True, "ยกเลิกคำขอแล้ว ไม่มีอะไรถูกเปลี่ยน")
            except ValueError as error:
                set_flash(False, str(error))
            st.rerun()
