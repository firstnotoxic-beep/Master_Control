# หน้าระบบ: Skills การสำรองค่า และประวัติการทำงาน
from __future__ import annotations

import streamlit as st

from app.ui import (
    ALERT_TITLES,
    LEVEL_LABELS,
    RISK_LABELS,
    STATUS_LABELS,
    label,
    local_time,
    set_flash,
)
from core.alerts import AlertEngine
from core.audit import query_action_log
from core.commands import handle_command
from core.config_backup import (
    create_config_backup,
    list_config_backups,
    request_config_restore,
)
from core.db import DEFAULT_DB_PATH
from core.skills import SkillRegistry


def run_and_report(command: str) -> None:
    result = handle_command(command, DEFAULT_DB_PATH)
    set_flash(result["ok"], result["message"])
    st.rerun()


def show_skill(skill: dict) -> None:
    name = skill["name"]
    with st.container(border=True):
        st.markdown(f"**{name}**")
        st.badge("เปิดอยู่" if skill["enabled"] else "ปิดอยู่", color="green" if skill["enabled"] else "gray")
        st.text(skill["description"])
        if skill["last_error"]:
            st.badge("พบปัญหา", color="red")
            st.text(skill["last_error"])
        if skill["actions"]:
            with st.expander("สิทธิ์ที่ขอ"):
                st.dataframe(
                    [
                        {
                            "งาน": action["id"],
                            "สิทธิ์": ", ".join(action["requested_capabilities"]) or "ไม่มี",
                            "ความเสี่ยง": RISK_LABELS[action["final_risk"]][0],
                            "ต้องอนุมัติ": "ใช่" if action["approval_required"] else "ไม่",
                            "ไฟล์ที่ใช้": ", ".join(action["target_paths"]) or "ไม่ระบุ",
                        }
                        for action in skill["actions"]
                    ],
                    hide_index=True,
                    width="stretch",
                )
        if skill["enabled"]:
            if st.button("ปิด Skill", key=f"disable-{name}"):
                run_and_report(f"skill disable {name}")
        elif skill["actions"]:
            reviewed = st.checkbox("ฉันตรวจสิทธิ์และซอร์สโค้ดแล้ว", key=f"reviewed-{name}")
            if st.button("เปิด Skill", key=f"enable-{name}", disabled=not reviewed):
                run_and_report(f"skill enable {name} confirm")


st.title("ระบบ")
skills_tab, backup_tab, log_tab, alert_tab = st.tabs(
    ["Skills", "สำรองค่า", "ประวัติ", "ประวัติการเตือน"]
)

with skills_tab:
    st.caption("Skill เป็นโค้ดที่รันในโปรแกรมนี้โดยตรง เปิดเฉพาะอันที่คุณเชื่อถือ")
    for item in SkillRegistry(db_path=DEFAULT_DB_PATH).list_skills():
        show_skill(item)

with backup_tab:
    if st.button("สำรองการตั้งค่าตอนนี้", type="primary"):
        try:
            set_flash(True, f"สร้างไฟล์สำรองแล้ว: {create_config_backup().name}")
        except (OSError, TypeError, ValueError, RuntimeError) as error:
            set_flash(False, f"สำรองไม่สำเร็จ: {error}")
        st.rerun()
    try:
        backups = [path.name for path in list_config_backups()]
    except (OSError, ValueError) as error:
        backups = []
        st.error("อ่านรายการไฟล์สำรองไม่ได้")
        st.text(str(error))
    if backups:
        selected = st.selectbox("ไฟล์สำรอง", backups)
        if st.button("ขอกู้คืนไฟล์นี้"):
            try:
                request_config_restore(selected, DEFAULT_DB_PATH)
                set_flash(True, "สร้างคำขอแล้ว ยังไม่มีอะไรเปลี่ยน ไปที่หน้าอนุมัติเพื่อยืนยัน")
            except (OSError, TypeError, ValueError, RuntimeError) as error:
                set_flash(False, f"สร้างคำขอไม่สำเร็จ: {error}")
            st.rerun()
    else:
        st.caption("ยังไม่มีไฟล์สำรองที่ใช้ได้")

with log_tab:
    from_col, to_col = st.columns(2)
    date_from = from_col.date_input("ตั้งแต่", value=None, format="DD/MM/YYYY")
    date_to = to_col.date_input("ถึง", value=None, format="DD/MM/YYYY")
    skill_col, result_col = st.columns(2)
    skill_name = skill_col.text_input("ชื่อ Skill", placeholder="ทั้งหมด")
    status = result_col.selectbox(
        "ผลลัพธ์",
        [None, *(key for key in STATUS_LABELS if key not in {"pending", "done"})],
        format_func=lambda value: "ทั้งหมด" if value is None else STATUS_LABELS[value],
    )
    st.caption("ตัวกรองวันที่ใช้เวลา UTC ซึ่งช้ากว่าไทย 7 ชั่วโมง")
    try:
        rows = query_action_log(
            DEFAULT_DB_PATH,
            date_from=date_from,
            date_to=date_to,
            skill=skill_name.strip() or None,
            result=status,
            limit=200,
        )
    except (TypeError, ValueError):
        st.error("ตัวกรองไม่ถูกต้อง ตรวจช่วงวันที่และชื่อ Skill อีกครั้ง")
    else:
        st.dataframe(
            [
                {
                    "เวลา": local_time(row["created_at"]),
                    "งาน": row["action"],
                    "ผลลัพธ์": label(STATUS_LABELS, row["status"]),
                    "ความเสี่ยง": RISK_LABELS.get(row["risk_level"], (row["risk_level"],))[0],
                    "โดย": row["actor"],
                    "รายละเอียด": row["details"],
                }
                for row in rows
            ],
            hide_index=True,
            width="stretch",
        )

with alert_tab:
    history = AlertEngine(DEFAULT_DB_PATH).history()
    if history:
        st.dataframe(
            [
                {
                    # Alert times are stored in local time already.
                    "เวลา": alert["first_seen"].replace("T", " "),
                    "ระดับ": label(LEVEL_LABELS, alert["level"]),
                    "เรื่อง": label(ALERT_TITLES, alert["title"]),
                    "ข้อความ": alert["message"],
                }
                for alert in history
            ],
            hide_index=True,
            width="stretch",
        )
    else:
        st.caption("ยังไม่มีประวัติการเตือน")
