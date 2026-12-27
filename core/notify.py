# ส่งการแจ้งเตือนเข้า Windows, Discord และ Telegram (สำรอง) โดยแอปไม่หยุดเมื่อช่องทางล้มเหลว
"""Send notifications. Test the phone channels with: python -m core.notify"""
from __future__ import annotations

import logging
import os
import platform
from datetime import datetime
from enum import StrEnum
from pathlib import Path

import requests
from dotenv import load_dotenv

from core.db import DEFAULT_DB_PATH, execute, fetch_all, init_db

logger = logging.getLogger(__name__)
load_dotenv()

MAX_LENGTH = 1900  # Discord refuses messages over 2,000 characters.
RETRY_HOURS = 12


class NotificationLevel(StrEnum):
    NORMAL = "Normal"
    WARNING = "Warning"
    CRITICAL = "Critical"


def send_notification(
    title: str,
    message: str,
    level: NotificationLevel = NotificationLevel.NORMAL,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict[str, str]:
    init_db(db_path)
    results: dict[str, str] = {}
    _try_channel("windows_toast", title, message, level, db_path, results)
    if _send_to_phone(title, message, level, db_path, results):
        # The PC may have just started without a network, so try again later.
        _record("phone", title, message, level, "waiting", None, db_path)
    return results


def send_to_phone(title: str, message: str, db_path: str | Path = DEFAULT_DB_PATH) -> bool:
    """Send to Discord or Telegram without a Windows popup. True if one accepted it."""
    results: dict[str, str] = {}
    _send_to_phone(title, message, NotificationLevel.NORMAL, db_path, results)
    return "sent" in results.values()


def _send_to_phone(
    title: str,
    message: str,
    level: NotificationLevel,
    db_path: str | Path,
    results: dict[str, str],
    record_failure: bool = True,
) -> bool:
    """Try Discord, then Telegram if Discord failed. Return True if a retry can help."""
    discord_error = _try_channel("discord", title, message, level, db_path, results, record_failure)
    if discord_error is None or not _telegram_ready():
        return _is_temporary(discord_error)
    telegram_error = _try_channel("telegram", title, message, level, db_path, results, record_failure)
    if telegram_error is None:
        return False
    return _is_temporary(discord_error) or _is_temporary(telegram_error)


def _is_temporary(error: Exception | None) -> bool:
    if isinstance(error, (requests.ConnectionError, requests.Timeout)):
        return True
    response = getattr(error, "response", None)
    return response is not None and (response.status_code == 429 or response.status_code >= 500)


def retry_waiting(db_path: str | Path = DEFAULT_DB_PATH) -> bool:
    """Send everything that no phone channel accepted, as one message. True if delivered."""
    init_db(db_path)
    execute(
        "UPDATE notifications SET status = 'failed', error = 'ส่งไม่ได้จนหมดเวลา'"
        " WHERE status = 'waiting' AND created_at <= datetime('now', ?)",
        (f"-{RETRY_HOURS} hours",),
        db_path,
    )
    rows = fetch_all(
        "SELECT id, title, message, datetime(created_at, 'localtime') AS local_time"
        " FROM notifications WHERE status = 'waiting' ORDER BY id DESC",
        db_path=db_path,
    )
    if not rows:
        return False
    # Newest first, because a very long message is cut at the end.
    lines = [
        f"{datetime.fromisoformat(row['local_time']):%d/%m %H:%M} {row['title']}: {row['message']}"
        for row in rows
    ]
    results: dict[str, str] = {}
    # This runs every minute, so a long outage must not fill the log.
    can_retry = _send_to_phone(
        f"ส่งช้า {len(rows)} รายการ",
        "\n".join(lines),
        NotificationLevel.WARNING,
        db_path,
        results,
        record_failure=False,
    )
    if can_retry:
        return False
    delivered = "sent" in results.values()
    for row in rows:
        execute(
            "UPDATE notifications SET status = ? WHERE id = ?",
            ("sent" if delivered else "failed", row["id"]),
            db_path,
        )
    return delivered


def _try_channel(
    channel: str,
    title: str,
    message: str,
    level: NotificationLevel,
    db_path: str | Path,
    results: dict[str, str],
    record_failure: bool = True,
) -> Exception | None:
    # Looked up here so that tests can replace a sender.
    sender = {
        "windows_toast": _send_windows_toast,
        "discord": _send_discord,
        "telegram": _send_telegram,
    }[channel]
    try:
        sender(title, message, level)
    except (ImportError, OSError, RuntimeError, requests.RequestException) as error:
        # A request error contains the webhook URL or the bot token, which are secrets.
        reason = f"ส่งไม่สำเร็จ ({type(error).__name__})" if isinstance(error, requests.RequestException) else str(error)
        results[channel] = "failed"
        if record_failure:
            logger.error("%s notification failed: %s", channel, reason)
            _record(channel, title, message, level, "failed", reason, db_path)
        return error
    results[channel] = "sent"
    _record(channel, title, message, level, "sent", None, db_path)
    return None


def _record(
    channel: str,
    title: str,
    message: str,
    level: NotificationLevel,
    status: str,
    error: str | None,
    db_path: str | Path,
) -> None:
    execute(
        """
        INSERT INTO notifications (channel, level, title, message, status, error)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (channel, level.value, title, message, status, error),
        db_path,
    )


def _send_windows_toast(title: str, message: str, level: NotificationLevel) -> None:
    if platform.system() != "Windows":
        raise RuntimeError("Windows toast ใช้ได้เฉพาะ Windows")
    from winotify import Notification

    toast = Notification(app_id="MasterControl", title=title, msg=message)
    toast.show()


def _setting(name: str) -> str:
    return os.getenv(name, "").strip()


def _shorten(text: str) -> str:
    return text if len(text) <= MAX_LENGTH else f"{text[:MAX_LENGTH]}\n(ข้อความยาวเกิน ดูต่อที่ dashboard)"


def _send_discord(title: str, message: str, level: NotificationLevel) -> None:
    webhook_url = _setting("DISCORD_WEBHOOK_URL")
    if not webhook_url:
        raise RuntimeError("ยังไม่ได้ตั้งค่า DISCORD_WEBHOOK_URL ใน .env")
    response = requests.post(
        webhook_url,
        json={
            "content": _shorten(f"**[{level.value}] {title}**\n{message}"),
            # Task and sender names come from other people and must not ping anyone.
            "allowed_mentions": {"parse": []},
        },
        timeout=10,
    )
    response.raise_for_status()


def _telegram_ready() -> bool:
    return bool(_setting("TELEGRAM_BOT_TOKEN") and _setting("TELEGRAM_CHAT_ID"))


def _send_telegram(title: str, message: str, level: NotificationLevel) -> None:
    if not _telegram_ready():
        raise RuntimeError("ยังไม่ได้ตั้งค่า TELEGRAM_BOT_TOKEN และ TELEGRAM_CHAT_ID ใน .env")
    response = requests.post(
        f"https://api.telegram.org/bot{_setting('TELEGRAM_BOT_TOKEN')}/sendMessage",
        json={
            "chat_id": _setting("TELEGRAM_CHAT_ID"),
            "text": _shorten(f"[{level.value}] {title}\n{message}"),
        },
        timeout=10,
    )
    response.raise_for_status()


def main() -> int:
    """Test both phone channels, because Telegram is otherwise used only when Discord fails."""
    failed = False
    for channel, sender in (("Discord", _send_discord), ("Telegram", _send_telegram)):
        try:
            sender("ทดสอบ", f"MasterControl ส่งเข้า {channel} ได้", NotificationLevel.NORMAL)
            print(f"{channel}: ส่งแล้ว เปิดดูในแอปว่าข้อความถึงจริง")
        except requests.RequestException as error:
            status = getattr(error.response, "status_code", None)
            print(f"{channel}: ส่งไม่สำเร็จ ({type(error).__name__}{f' {status}' if status else ''})")
            failed = True
        except RuntimeError as error:
            print(f"{channel}: {error}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
