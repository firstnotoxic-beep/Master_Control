# หยุดและเปิด OpenClaw ด้วยคำสั่งของมันเอง แล้วตรวจผลจากพอร์ตจริง
"""Stop and start the OpenClaw Gateway through its own service command."""
from __future__ import annotations

import logging
import socket
import subprocess
import time

LOGGER = logging.getLogger(__name__)
DEFAULT_PORT = 18789
# On the owner's PC the start command took 66 seconds because it waits for the Gateway.
COMMAND_TIMEOUT_SECONDS = 180
CHECK_ATTEMPTS = 10


def is_listening(port: int) -> bool:
    """Tell whether anything answers on this PC's OpenClaw port."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def _run(command: str, *arguments: str) -> None:
    # The arguments are constants and the path comes from the owner's config.
    try:
        completed = subprocess.run(
            [command, "gateway", *arguments],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        LOGGER.error("OpenClaw command failed: %s", error)
        return
    if completed.returncode:
        LOGGER.error("OpenClaw command exited with code %s", completed.returncode)


def _wait_until(port: int, listening: bool) -> bool:
    for attempt in range(CHECK_ATTEMPTS):
        if is_listening(port) is listening:
            return True
        if attempt < CHECK_ATTEMPTS - 1:
            time.sleep(1)
    return False


def stop_gateway(command: str, port: int) -> bool:
    # OpenClaw needs --force because no one is typing in a terminal here.
    _run(command, "stop", "--force")
    return _wait_until(port, listening=False)


def start_gateway(command: str, port: int) -> bool:
    _run(command, "start")
    return _wait_until(port, listening=True)
