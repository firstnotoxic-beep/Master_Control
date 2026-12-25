# หน้าเครื่อง: ค่าการทำงานแบบอ่านอย่างเดียว และการเปลี่ยนโหมด
from __future__ import annotations

import json

import streamlit as st

from app.ui import MODE_LABELS, label, local_time, set_flash
from core.commands import handle_command
from core.db import DEFAULT_DB_PATH, fetch_one
from core.telemetry import read_telemetry


def show_telemetry() -> None:
    data = read_telemetry()
    cpu, ram = st.columns(2)
    cpu.metric("CPU", f"{data['cpu_percent']:.0f}%", border=True)
    ram.metric(
        "RAM",
        f"{data['ram_used_mb'] / 1024:.1f} / {data['ram_total_mb'] / 1024:.1f} GB",
        border=True,
    )
    if data["gpu_name"] is None:
        st.caption("อ่านค่า GPU ไม่ได้")
    else:
        vram, temperature = st.columns(2)
        vram.metric(
            "VRAM",
            f"{data['vram_used_mb'] / 1024:.1f} / {data['vram_total_mb'] / 1024:.1f} GB",
            border=True,
        )
        temperature.metric("อุณหภูมิ GPU", f"{data['gpu_temperature_c']:.0f} °C", border=True)
        st.caption(data["gpu_name"])
    st.markdown("**โปรแกรมที่ใช้ RAM มากสุด**")
    st.dataframe(
        [
            {"โปรแกรม": item["name"], "PID": item["pid"], "RAM (MB)": round(item["ram_mb"])}
            for item in data["top_processes"]
        ],
        hide_index=True,
        width="stretch",
    )


def request(command: str) -> None:
    result = handle_command(command, DEFAULT_DB_PATH)
    set_flash(
        result["ok"],
        "สร้างคำขอแล้ว ยังไม่มีอะไรเปลี่ยน ไปที่หน้าอนุมัติเพื่อตรวจและยืนยัน"
        if result["ok"]
        else result["message"],
    )
    st.rerun()


st.title("เครื่อง")
if st.toggle("อัปเดตทุก 5 วินาที", help="ปิดไว้ตอนเล่นเกมเพื่อประหยัดทรัพยากร"):
    st.fragment(show_telemetry, run_every="5s")()
elif st.button("อ่านค่าตอนนี้", icon=":material/refresh:"):
    show_telemetry()
else:
    st.caption("ยังไม่ได้อ่านค่า กดปุ่มเมื่อต้องการดู")

st.subheader("เปลี่ยนโหมด")
st.caption("ปุ่มจะสร้างรายการโปรแกรมให้ตรวจก่อน ไม่ปิดโปรแกรมทันที")
gaming_col, focus_col = st.columns(2)
if gaming_col.button("โหมดเล่นเกม", icon=":material/sports_esports:", width="stretch"):
    request("gaming mode")
if focus_col.button("โหมดโฟกัส", icon=":material/center_focus_strong:", width="stretch"):
    request("focus mode")

session = fetch_one(
    "SELECT id, mode_name, closed_processes, created_at FROM mode_sessions ORDER BY id DESC LIMIT 1",
    db_path=DEFAULT_DB_PATH,
)
if session is not None:
    closed = [item["name"] for item in json.loads(session["closed_processes"])]
    with st.container(border=True):
        st.markdown(f"**ล่าสุด: {label(MODE_LABELS, session['mode_name'])}**")
        st.caption(local_time(session["created_at"]))
        st.text(f"ปิดไป: {', '.join(closed)}" if closed else "ไม่ได้ปิดโปรแกรมใด")
        if closed and st.button("ขอเปิดโปรแกรมคืน"):
            request(f"restore mode {session['id']}")
