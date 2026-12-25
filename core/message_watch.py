# ดูการแจ้งเตือนของ Windows จากแอปที่เจ้าของเลือก เพื่อเตือนข้อความด่วนเท่านั้น
"""Watch Windows notifications for urgent messages. It never replies or stores message text.

Check what Windows allows with: python -m core.message_watch
"""
from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple

from core.alerts import (
    AlertEngine,
    get_alert_setting,
    load_alert_config,
    set_alert_setting,
)
from core.db import DEFAULT_DB_PATH

LAST_SEEN = "messages_last_seen"
PROBLEM = "messages_problem"


class Message(NamedTuple):
    app: str
    sender: str
    text: str
    created: datetime


async def _read_windows() -> list[Message]:
    # Imported here because the packages are optional and exist only on Windows.
    from winrt.windows.ui.notifications import (
        KnownNotificationBindings,
        NotificationKinds,
    )
    from winrt.windows.ui.notifications.management import (
        UserNotificationListener,
        UserNotificationListenerAccessStatus,
    )

    listener = UserNotificationListener.current
    if await listener.request_access_async() != UserNotificationListenerAccessStatus.ALLOWED:
        raise PermissionError("Windows ยังไม่อนุญาตให้อ่านการแจ้งเตือน")
    messages = []
    for item in await listener.get_notifications_async(NotificationKinds.TOAST):
        try:
            app = item.app_info.display_info.display_name
            binding = item.notification.visual.get_binding(KnownNotificationBindings.toast_generic)
            texts = [element.text for element in binding.get_text_elements()] if binding else []
        except (AttributeError, OSError):
            continue  # Some programs send notifications without an app name.
        messages.append(
            Message(app, texts[0] if texts else "", "\n".join(texts[1:]), item.creation_time)
        )
    return messages


def read_messages() -> list[Message]:
    try:
        return asyncio.run(_read_windows())
    except ImportError:
        raise RuntimeError("ยังไม่ได้ติดตั้ง requirements-messages.txt หรือไม่ใช่ Windows") from None


def poll(engine: AlertEngine, now: datetime | None = None) -> int:
    """Raise one notice for each new urgent message; return how many."""
    config: dict[str, Any] = load_alert_config(engine.config_path).get("messages", {})
    if not config.get("enabled", False):
        return 0
    db_path: str | Path = engine.db_path
    seen = get_alert_setting(LAST_SEEN, db_path)
    if seen is None:
        # Start with new messages, not with everything already on screen.
        set_alert_setting(LAST_SEEN, (now or datetime.now(UTC)).isoformat(), db_path)
        return 0
    try:
        messages = read_messages()
    except (OSError, RuntimeError) as error:
        set_alert_setting(PROBLEM, str(error), db_path)
        return 0
    if get_alert_setting(PROBLEM, db_path):
        set_alert_setting(PROBLEM, "", db_path)
    apps = {str(name).casefold() for name in config.get("apps", [])}
    since = datetime.fromisoformat(seen)
    new = sorted((item for item in messages if item.created > since), key=lambda item: item.created)
    count = 0
    for item in new:
        if item.app.casefold() in apps:
            count += engine.notify_message(item.app, item.sender, item.text, item.created) is not None
    if new:
        set_alert_setting(LAST_SEEN, new[-1].created.isoformat(), db_path)
    return count


def problem(db_path: str | Path = DEFAULT_DB_PATH) -> str | None:
    if not load_alert_config().get("messages", {}).get("enabled", False):
        return None
    return get_alert_setting(PROBLEM, db_path) or None


def main() -> int:
    """Show only app names, so the output can be shared without message text."""
    try:
        messages = read_messages()
    except PermissionError as error:
        print(f"{error} เปิดที่ Settings > Privacy & security > Notifications")
        return 0
    except (OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"อ่านได้ มีการแจ้งเตือน {len(messages)} รายการ")
    for app in sorted({item.app for item in messages}):
        readable = any(item.app == app and item.sender and item.text for item in messages)
        print(f"- {app}: {'เห็นผู้ส่งและข้อความ' if readable else 'ไม่เห็นข้อความ'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
