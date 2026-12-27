# เรียก AI ตัวอื่นผ่าน CLI ทางการ แบบข้อความล้วน ไม่ให้อ่านไฟล์หรือรันคำสั่ง
"""Run the official GPT, Claude, and Gemini command-line programs as text-only chats.

Each command turns off the program's own tools, because these programs can normally read files.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

TIMEOUT_SECONDS = 180
CHAT_ID = re.compile(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
# With these set, a program could bill a paid API account instead of using the owner's plan.
API_KEYS = (
    "OPENAI_API_KEY", "CODEX_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
    "GEMINI_API_KEY", "GOOGLE_API_KEY",
)
# Checked against Codex CLI 0.172.0: its model is then offered no file, shell, or web tool.
CODEX_OFF = (
    "shell_tool", "unified_exec", "apps", "plugins", "hooks", "browser_use", "browser_use_external",
    "in_app_browser", "computer_use", "image_generation", "view_image", "multi_agent", "code_mode_host",
    "workspace_dependencies", "tool_suggest", "skill_search", "goals", "sleep_tool",
)
CODEX_SETTINGS = (
    'web_search="disabled"', "include_environment_context=false", "include_permissions_instructions=false",
    "skills.include_instructions=false", "skills.bundled.enabled=false", "project_doc_max_bytes=0",
)
GEMINI_DENY = '[[rule]]\ntoolName = "*"\ndecision = "deny"\npriority = 999\n'
# Replaces the built-in coding instructions, which describe this PC's folders.
SYSTEM_PROMPT = "Answer the question in text only."


@dataclass(frozen=True)
class Provider:
    label: str
    company: str
    program: str
    # These personal instruction files would be sent along, and no option turns them off.
    personal_files: tuple[str, ...] = ()
    card_note: str = ""


PROVIDERS = {
    "gpt": Provider("GPT", "OpenAI", "codex", (".codex/AGENTS.md", ".codex/AGENTS.override.md")),
    "claude": Provider("Claude", "Anthropic", "claude"),
    "gemini": Provider(
        "Gemini", "Google", "gemini", (".gemini/GEMINI.md",),
        # Seen with Gemini CLI: its first message names a folder inside the user's home.
        "Gemini จะเห็นชื่อบัญชี Windows ของคุณด้วย",
    ),
}


class AiError(ValueError):
    """The other AI cannot be used or did not answer."""


def find_program(provider: str) -> str:
    """Return the program's path, or explain why it must not be used now."""
    info = PROVIDERS[provider]
    path = shutil.which(info.program)
    if path is None:
        raise AiError(f"ยังไม่ได้ติดตั้งโปรแกรม {info.program} สำหรับ {info.label}")
    for name in info.personal_files:
        personal = Path.home() / name
        if personal.is_file() and personal.read_bytes().strip():
            raise AiError(f"ไม่ส่ง เพราะ {info.label} จะได้เนื้อหาในไฟล์ส่วนตัว ~/{name} ไปด้วย")
    return path


def _chat_folder(files: Path) -> Path:
    """Return an empty folder whose path does not contain the owner's account name."""
    shared = os.environ.get("PROGRAMDATA") if os.name == "nt" else None
    folder = Path(shared) / "MasterControl" / "ai_chat" if shared else files / "chat"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def ask(provider: str, text: str, chat_id: str | None, files: Path) -> tuple[str, str]:
    """Send one message in a new chat, or in chat_id. Return the chat id and the answer.

    files is a MasterControl folder for this module's own settings files.
    """
    if chat_id is not None and not CHAT_ID.fullmatch(chat_id):
        raise AiError("รหัสแชตไม่ถูกต้อง")
    path = find_program(provider)
    files.mkdir(parents=True, exist_ok=True)
    folder = _chat_folder(files)
    if provider == "gpt":
        return _ask_gpt(path, text, chat_id, folder)
    new_id = chat_id or str(uuid.uuid4())
    continue_chat = ["--resume" if chat_id else "--session-id", new_id]
    extra: dict[str, str] = {}
    if provider == "claude":
        command = [
            path, "--print", "--output-format", "json", "--tools", "", "--safe-mode",
            "--strict-mcp-config", "--system-prompt", SYSTEM_PROMPT, *continue_chat,
        ]
        field = "result"
    else:
        policy, prompt = files / "gemini-no-tools.toml", files / "gemini-system.md"
        policy.write_text(GEMINI_DENY, encoding="utf-8")
        prompt.write_text(SYSTEM_PROMPT, encoding="utf-8")
        extra["GEMINI_SYSTEM_MD"] = str(prompt)
        command = [
            path, "--output-format", "json", "--approval-mode", "plan", "--policy", str(policy),
            "--extensions", "none", "--allowed-mcp-server-names", "none", "--skip-trust", *continue_chat,
        ]
        field = "response"
    code, output = _run(command, text, folder, extra)
    try:
        answer = json.loads(output[output.index("{"):])
    except ValueError as error:
        raise AiError(f"{PROVIDERS[provider].label} ไม่ตอบ (รหัส {code})") from error
    value = answer.get(field)
    if code or answer.get("is_error") or not isinstance(value, str) or not value.strip():
        raise AiError(f"{PROVIDERS[provider].label} ตอบไม่สำเร็จ (รหัส {code})")
    return new_id, value.strip()


def _ask_gpt(path: str, text: str, chat_id: str | None, folder: Path) -> tuple[str, str]:
    _code, status = _run([path, "login", "status"], "", folder)
    if "Logged in using ChatGPT" not in status:
        raise AiError("Codex CLI ไม่ได้ล็อกอินด้วยบัญชี ChatGPT จึงไม่ส่ง เพื่อกันค่าใช้จ่าย API")
    command = [
        path, "exec", "--json", "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules",
        "--sandbox", "read-only", "--cd", str(folder),
    ]
    for feature in CODEX_OFF:
        command += ["--disable", feature]
    for setting in CODEX_SETTINGS:
        command += ["--config", setting]
    command += ["resume", chat_id, "-"] if chat_id else ["-"]
    code, output = _run(command, text, folder)
    answers: list[str] = []
    found_id = chat_id
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue  # Warnings are plain text.
        if not isinstance(event, dict):
            continue
        if event.get("type") == "thread.started":
            found_id = event.get("thread_id")
        item = event.get("item") or {}
        if event.get("type") == "item.completed" and item.get("type") == "agent_message":
            answers.append(str(item.get("text", "")))
    answer = "\n".join(answers).strip()
    if code or not answer or not isinstance(found_id, str) or not CHAT_ID.fullmatch(found_id):
        raise AiError(f"GPT ตอบไม่สำเร็จ (รหัส {code}) อาจหมดโควตาหรือต้องล็อกอินใหม่")
    return found_id, answer


def _run(
    command: list[str], text: str, folder: Path, extra: dict[str, str] | None = None
) -> tuple[int, str]:
    """Run a fixed command. The message goes through stdin, never into the command line."""
    environment = {key: value for key, value in os.environ.items() if key.upper() not in API_KEYS}
    environment.update(extra or {})
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=folder,
            env=environment,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as error:
        raise AiError(f"เปิดโปรแกรมไม่ได้ ({type(error).__name__})") from error
    try:
        output, _ = process.communicate(text.encode("utf-8"), timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired as error:
        _stop(process)
        raise AiError("รอคำตอบนานเกินไป จึงหยุดแล้ว") from error
    return process.returncode, output.decode("utf-8", errors="replace")


def _stop(process: subprocess.Popen[bytes]) -> None:
    if os.name == "nt":
        # npm programs start through a .cmd file, so the real program is a child process.
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, check=False, timeout=30
        )
    else:
        process.kill()
    process.communicate()
