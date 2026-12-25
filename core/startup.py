# เปิดหรือปิดการรันตัวเตือนพร้อม Windows ด้วยไฟล์เดียวในโฟลเดอร์ Startup
"""Start reminders when the owner signs in. Run with: python -m core.startup on | off"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
FILE_NAME = "MasterControl reminders.cmd"


def startup_file() -> Path:
    appdata = os.getenv("APPDATA")
    if os.name != "nt" or not appdata:
        raise RuntimeError("คำสั่งนี้ใช้ได้เฉพาะ Windows")
    return Path(appdata) / "Microsoft/Windows/Start Menu/Programs/Startup" / FILE_NAME


def script(python: Path, project: Path) -> str:
    # A percent sign in a path must be doubled inside a batch file.
    program, folder = (str(path).replace("%", "%%") for path in (python, project))
    return (
        "@echo off\r\nchcp 65001 >nul\r\n"
        f'start "" /d "{folder}" "{program}" -m core.scheduler\r\n'
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Start MasterControl reminders with Windows")
    parser.add_argument("state", choices=("on", "off"))
    state = parser.parse_args().state
    try:
        target = startup_file()
        if state == "off":
            target.unlink(missing_ok=True)
            print("ปิดการรันพร้อม Windows แล้ว ตัวเตือนที่เปิดอยู่ยังทำงานจนกว่าจะปิดเครื่อง")
            return 0
        # pythonw runs without a window.
        python = Path(sys.executable).with_name("pythonw.exe")
        if not python.is_file():
            raise RuntimeError(f"ไม่พบ {python}")
        target.write_bytes(script(python, PROJECT).encode("utf-8"))
    except (OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"ตัวเตือนจะเริ่มเองเมื่อเข้าสู่ระบบ Windows ครั้งหน้า\n{target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
