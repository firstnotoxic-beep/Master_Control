# ต่อบอต OpenClaw กับ Discord โดยเจ้าของพิมพ์ token เองและ token ไม่ถูกแสดง
"""Let the owner chat with the bot and approve its requests in Discord direct messages.

Run with: python scripts/connect_discord.py
Telegram keeps working as the backup.
"""
from __future__ import annotations

import getpass
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.connect_freellmapi import CONFIG, SetupError, run_openclaw

API = "https://discord.com/api/v10"
TOKEN_NAME = "DISCORD_BOT_TOKEN"
# Discord's "Message Content Intent" switch: on for a large bot, or on for a small one.
MESSAGE_CONTENT = (1 << 18) | (1 << 19)
WARNING = """บอตจะรับข้อความและให้กดอนุมัติได้เฉพาะแชตส่วนตัวกับบัญชี Discord ของคุณ
ข้อความที่คุยจะผ่าน Discord และ AI ที่บอตใช้อยู่ ขั้นตอนสร้างบอตอยู่ใน docs/DISCORD.md"""


def check_token(token: str) -> str:
    """Confirm the token and the required switch with Discord; return the bot's name."""
    try:
        response = requests.get(
            f"{API}/applications/@me",
            headers={"Authorization": f"Bot {token}"},
            timeout=15,
            allow_redirects=False,
        )
    except requests.RequestException:
        raise SetupError("ต่อ Discord ไม่ได้ ตรวจอินเทอร์เน็ตแล้วลองใหม่") from None
    if response.status_code == 401:
        raise SetupError("token ไม่ถูกต้อง กด Reset Token ในหน้า Bot แล้วลองใหม่")
    if response.status_code != 200:
        raise SetupError(f"Discord ตอบ HTTP {response.status_code}")
    application = response.json()
    if not application.get("flags", 0) & MESSAGE_CONTENT:
        raise SetupError("ยังไม่ได้เปิด Message Content Intent ในหน้า Bot ของ Discord")
    return str(application.get("name", "bot"))


def build_patch(config: dict[str, Any], owner_id: str) -> dict[str, Any]:
    """Return only the changes. Arrays replace the old value, so keep its items."""
    plugins: dict[str, Any] = {"entries": {"discord": {"enabled": True}}}
    if allowed := config.get("plugins", {}).get("allow"):
        plugins["allow"] = list(dict.fromkeys([*allowed, "discord"]))
    return {
        "channels": {
            "discord": {
                "enabled": True,
                "token": {"source": "env", "provider": "default", "id": TOKEN_NAME},
                # Only the owner, only in direct messages.
                "dmPolicy": "allowlist",
                "allowFrom": [owner_id],
                "groupPolicy": "disabled",
                "configWrites": False,
                "execApprovals": {"enabled": True, "approvers": [owner_id], "target": "dm"},
            }
        },
        "plugins": plugins,
    }


def save_token(env_path: Path, token: str) -> None:
    """Put the token in OpenClaw's own .env and keep every other line."""
    old = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    lines = [line for line in old if not line.startswith(f"{TOKEN_NAME}=")]
    temporary = env_path.with_name(".env.new")
    temporary.write_text("\n".join([*lines, f"{TOKEN_NAME}={token}"]) + "\n", encoding="utf-8", newline="\n")
    temporary.replace(env_path)


def connect(command: str, token: str, owner_id: str, config_path: Path) -> None:
    try:
        original = config_path.read_bytes()
        patch = build_patch(json.loads(original), owner_id)
        backup = config_path.with_name(f"openclaw.json.pre-discord-{datetime.now():%Y%m%d-%H%M%S}")
        with backup.open("xb") as file:
            file.write(original)
    except (OSError, ValueError):
        raise SetupError(f"อ่านหรือสำรอง {config_path} ไม่ได้ จึงยังไม่ได้แก้อะไร") from None
    print(f"สำรองค่าเดิมไว้ที่ {backup}")
    version = re.search(r"\d+\.\d+\.\d+", run_openclaw(command, "--version", ""))
    if version is None:
        raise SetupError("อ่านรุ่นของ OpenClaw ไม่ได้")
    # Discord support is an official add-on. It must match the installed version.
    run_openclaw(command, "plugins", "install", f"npm:@openclaw/discord@{version.group()}", timeout=300)
    try:
        save_token(config_path.with_name(".env"), token)
    except OSError:
        raise SetupError("บันทึก token ไม่ได้") from None
    run_openclaw(command, "config", "patch", "--stdin", stdin=json.dumps(patch))
    run_openclaw(command, "config", "validate")
    run_openclaw(command, "gateway", "restart")


def main() -> int:
    command = shutil.which("openclaw")
    if not command:
        print("ไม่พบ openclaw", file=sys.stderr)
        return 1
    print(WARNING)
    owner_id = input("วาง User ID ของคุณ (ตัวเลข กด Enter เปล่าเพื่อยกเลิก): ").strip()
    if not owner_id:
        print("ยกเลิกแล้ว ไม่มีอะไรเปลี่ยน")
        return 0
    if not re.fullmatch(r"\d{17,20}", owner_id):
        print("User ID ต้องเป็นตัวเลข 17-20 หลัก", file=sys.stderr)
        return 1
    token = getpass.getpass("วาง Bot Token แล้วกด Enter (ตัวอักษรจะไม่แสดง): ").strip()
    if not token or not token.isascii() or any(character.isspace() for character in token):
        print("token ว่างหรือมีช่องว่าง ไม่มีอะไรเปลี่ยน", file=sys.stderr)
        return 1
    try:
        name = check_token(token)
        connect(command, token, owner_id, CONFIG)
    except SetupError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"ต่อกับบอต {name} แล้ว รอ 1-3 นาที แล้วส่งข้อความส่วนตัวหาบอตใน Discord เพื่อลอง")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
