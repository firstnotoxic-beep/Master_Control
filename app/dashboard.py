# จุดเริ่มของ dashboard: ตั้งค่าหน้าและเมนู 4 หน้า
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.ui import show_flash
from core.approval import pending
from core.db import DEFAULT_DB_PATH, init_db

init_db(DEFAULT_DB_PATH)
st.set_page_config(page_title="MasterControl", page_icon=":material/terminal:")

waiting = len(pending(DEFAULT_DB_PATH))
page = st.navigation(
    [
        st.Page("views/today.py", title="วันนี้", icon=":material/today:", default=True),
        st.Page("views/machine.py", title="เครื่อง", icon=":material/memory:"),
        st.Page(
            "views/approvals.py",
            title=f"อนุมัติ ({waiting})" if waiting else "อนุมัติ",
            icon=":material/fact_check:",
        ),
        st.Page("views/system.py", title="ระบบ", icon=":material/settings:"),
    ]
)
show_flash()
page.run()
