# MasterControl - STATUS (single source of truth)

> This file records the repository's implementation and verification status. The roadmap describes intended work; it does not make planned features complete.

## Verification policy
The owner can now run manual checks on the target Windows 11 machine. This does not make every feature VERIFIED: only checks explicitly listed in the Windows verification log below are owner-PC verified. Mock/CI evidence remains separate.

## Owner-PC Windows verification log — 2026-11-07
Environment: Windows 11 PowerShell, Python 3.12.10, project `.venv`.

Confirmed on the owner's PC:
- `python -m pip install -r requirements.txt` completed successfully.
- `ruff check .` passed; output: `All checks passed!`.
- `pytest -q` passed: 81 passed, 4 skipped.
- `python -c "from core.db import init_db; init_db()"` completed; subsequent diagnostics verified a reachable SQLite database, schema v4, and a readable/writable `action_log` probe.
- `python -m core.diagnostics check` returned `WARN` (not FAIL). Database, schema_version (4), the transactional `action_log` write probe, `data/`, and all four Skill manifests passed. `data/notes/`, `data/tasks/`, `data/brain_dump/`, `data/reports/`, and `data/logs/` were WARN because the directories do not exist yet; diagnostics intentionally did not create them. Output reported `read_only=true` and `persistent_changes=false`.
- The Streamlit dashboard launched using `streamlit run app/dashboard.py` and opened at `http://localhost:8501`.
- Dashboard command smoke checks: `help` returned supported commands; `status` returned `ระบบพร้อมทำงาน`; `skills` returned `Skill registry loaded`. The owner confirmed the dashboard lists all four built-in Skills as installed and disabled by default.
- Core task smoke check: `list tasks` returned 0 initially; `add task ทดสอบระบบ MasterControl` created Task ID 1; the dashboard displayed it as `pending`.
- The `task_list` Skill enable review displayed its action capability/risk metadata. Enable was not confirmed and Skill actions were not run. Attempting `run task_list.done` while disabled was rejected with `skill is not enabled or did not load: task_list`; Task ID 1 remains pending.

Not verified by this session: Windows toast/Discord notification delivery, telemetry accuracy against Task Manager/NVIDIA tools, process close/restore, alert scheduler and reminders, gaming/focus modes, existing-database v3→v4 data preservation, full Skill enable/run/disable behavior, file-path/reparse protections, MEDIUM+ approval behavior, audit filters, config backup/restore, and failure recovery. Do not mark the relevant phases fully VERIFIED from this partial pass.

## Owner-PC Windows verification log — 2026-12-25
Commit `fdad968`, run by an AI agent in the owner's editor. The owner answered yes to the three visual checks.

Confirmed on the owner's PC:
- `ruff check .` passed. `pytest -q`: 174 passed, 4 skipped.
- The dashboard listened on `127.0.0.1:8501` only.
- Old tasks remained after the schema v5 upgrade, and all four pages opened.
- `add task ทดสอบ due ...` saved a deadline about one hour ahead.
- The scheduler kept running for about 94 seconds, and the owner saw a Windows notification.
- Without `DISCORD_WEBHOOK_URL`, the scheduler logged the failed channel and continued.

Not tested in this pass: approvals, Gaming and Focus Mode, restore, Discord delivery, a second scheduler, start with Windows, the morning brief, Classroom, message notices, and OpenClaw. Headings below stay UNVERIFIED until all their checks are done.

## Owner-PC Windows verification log — 2026-12-26
Run by an AI agent on the owner's PC while the owner was away, at the owner's request. The checks used throwaway copies of the repository with their own databases and settings. Processes, files, notifications, and the dashboard were real. The agent gave the test approvals itself, only in those copies.

Confirmed:
- `ruff check .` passed. `pytest -q`: 190 passed, 4 skipped.
- Databases with the v1, v2, v3, and v4 schema moved to v5 and kept their task, approval, and log rows.
- Gaming Mode listed a real Notepad and left it open, closed it after approval, and refused the same approval again. Discord was never listed for closing.
- **Bug found and fixed:** restore never reopened Notepad. The example config had `Notepad.exe` without quotes, which TOML reads as a table. Both forms now work, and an unusable path is rejected. Restore then reopened a real Notepad.
- **Bug found and fixed:** starting OpenClaw took 66 seconds, but MasterControl stopped waiting after 60. It now waits up to 180. Stopping took 18 seconds.
- **Bug found and fixed:** previewing a Skill action created the database. A finished fix from 2026-11-27 had never been merged; it is now included, and preview writes nothing.
- Skills: enable, run, disable, a new process, path and junction escapes, a crash, a revoked permission, expired and denied requests, single use, and blocked audit logging behaved as designed.
- Config backup, HIGH approval, restore, rollback copy, and rejection of a changed backup worked. The backup did not contain `.env` data.
- Reminders: a bedtime notice fired at its time and a deadline notice was a Warning. Both reached Windows. Repeat, snooze, acknowledge, and vacation worked. The scheduler used 0.05 seconds of CPU in 100 seconds and 51 MB of RAM. A second scheduler exited with a message.
- GPU and RAM values matched `nvidia-smi` and Windows.
- All four dashboard pages opened with readable Thai text. One request was denied and one approved with the buttons, and only the approved one ran.
- Classroom passed 20 of 20 checks on Windows against a local fake Google server. **No real Google account was used.**
- The owner's scheduler was not running. It was started with the owner's startup file, and the morning brief reached Windows.

Known behavior: a Skill that rejects its input, such as a wrong file name, is disabled until it is enabled again.

Still open: Discord delivery (no webhook is set), a real Classroom account, LINE and Instagram, and a real Windows sign-in. Approval through Telegram passed later that day.

## Security and reliability fixes, round 1 (UNVERIFIED on Windows)

Tested with mocks only. Owner-PC checks are listed below.

- `.streamlit/config.toml` binds the dashboard to `127.0.0.1`. Previously Streamlit listened on every network interface.
- Gaming/Focus Mode compares process owners in the `DOMAIN\user` format that Windows returns. Previously every process was skipped.
- An approved Skill or mode action is claimed atomically with its `started` log and runs once. A mode must match the approved plan exactly.
- Approvals not used within 24 hours of the decision expire. Refused attempts get a new log row and no longer overwrite the original result.
- All of `data/` is gitignored.

Round 2 below closes the gaps that this round left open.

- [x] Run `python -m streamlit run app/dashboard.py` without an address option; confirm port 8501 listens on `127.0.0.1` only.
- [x] With only an empty Notepad open, request gaming mode; confirm Notepad is listed, stays open before approval, and closes after approval. Verified 2026-12-26.
- [x] Confirm the same approval cannot run a second time. Verified 2026-12-26.

## Reminders, gaming, and approval fixes, round 2 (UNVERIFIED on Windows)

Tested with mocks. The today page and a second scheduler process were also tried for real on Linux.

- Tasks accept a deadline: `add task TEXT due YYYY-MM-DD HH:MM`, or the form on the today page. `done task ID` finishes a task and closes its reminder. `remove task ID` takes it off the list instead.
- Only one scheduler runs per database. A failed check is logged and tried again the next minute. The today page warns when no scheduler is running.
- A Gaming Mode request lists tasks that are overdue or due within 24 hours.
- Gaming Mode can stop OpenClaw with `openclaw gateway stop --force`, and restore starts it again. Success is reported only after the local port changes. It is off until `[openclaw]` is set in `config/modes.toml`.
- Skill Python is imported only when an authorised action starts. Enabling a Skill checks its syntax and required functions without running it.
- `restore_mode` and `config_restore` approvals work once.

The scheduler starts with Windows only after `python -m core.startup on`. No reminder is sent while the PC is off or asleep. One-time reminders are sent late; see the next section.

- [x] Start `python -m core.scheduler`, add a task due in one hour, and confirm a Windows toast.
- [x] Start a second scheduler; confirm it exits and says one is already running. Verified 2026-12-26.
- [x] `[openclaw]` is set on the owner's PC, and a dry-run plan included OpenClaw. Confirm Gaming Mode stops it, RAM is freed, and restore brings it back. Verified 2026-12-26 from a throwaway copy: the Gateway stopped in 21 seconds and freed about 650 MB, restore took 65 seconds, and the bot answered steadily 90 seconds after restore began.

## One-time reminders and phone channels (UNVERIFIED on Windows)

This is item 1 of the delivery order. It was tested with mocks. The real scheduler was also run once on Linux against a local fake Discord server: a missed reminder waited while the server was down, then arrived once, marked as late.

- `remind TEXT at YYYY-MM-DD HH:MM` sends one notice at that time, also in quiet hours. `list reminders` and `cancel reminder ID` manage them. OpenClaw has the same three abilities as LOW tools. The database is now schema v6.
- If the PC was off or asleep, the reminder is sent when the scheduler runs again and shows the original time.
- Phone notices go to Discord. Telegram is used only when Discord fails. MasterControl cannot see a Discord message that was accepted but not shown on the phone.
- If no channel answers because of a network or server problem, all waiting notices are sent later as one message, for up to 12 hours. Wrong settings, such as a deleted webhook, are not retried.
- `python -m core.notify` sends a test to both channels.
- Fixed: the scheduler stopped completely if `config/alerts.toml` had no `[deadline]` section. A brief over 2,000 characters was refused by Discord; it is now shortened. Names in a notice can no longer ping people in Discord.

- [ ] Fill in `DISCORD_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN`, and `TELEGRAM_CHAT_ID` in `.env`, run `python -m core.notify`, and confirm both messages reach the phone.
- [x] Set a reminder a few minutes ahead through the real bot; it arrived in Windows once, 21 seconds after its time. Verified 2026-12-27 on the owner's PC through the local Gateway, not Telegram.
- [ ] Confirm the same in Discord.
- [ ] Set a reminder, turn the PC off past its time, and confirm the late notice after sign-in.

## Gaming Mode from chat (VERIFIED on Windows for OpenClaw only)

This is item 2 of the delivery order. Design and setup: [OPENCLAW.md](OPENCLAW.md).

It was tested with mocks, and once on Linux with a real OpenClaw 2026.11.34 Gateway, its web chat, a scripted model, and a harmless test program. Deny left the program open. Allow closed it through the scheduler. A run with no screen to show the card was refused and its request cancelled. Stopping OpenClaw itself was not part of that run.

The plugin was installed on the owner's PC on 2026-12-27 and OpenClaw reports it as enabled.

VERIFIED the same day: the owner asked in Telegram and pressed Allow once. The approval was recorded at 14:14:34, and the scheduler stopped OpenClaw at 14:15:13. Port 18789 was no longer open afterwards. No program on the allowlist was open, so closing one from chat was not tested on the PC. The result reached the owner only as a Windows notice, because no phone channel is set up.

- [x] The owner restored from the dashboard at 14:19 on 2026-12-27. The record says OpenClaw was running, and the bot answered in Telegram later that day.
- [ ] Repeat with an allowlisted program open; confirm that Allow closes only the programs on the card.

## Chat and approvals in Discord (prepared, NOT connected)

This is item 3 of the delivery order. `scripts/connect_discord.py` and [DISCORD.md](DISCORD.md) are ready. The settings were accepted by a real OpenClaw 2026.11.34 with the official Discord add-on and a fake token on Linux. Nothing was sent to Discord.

- [ ] The owner creates the bot and runs the script. Then confirm `/todo`, one Deny, and one Allow in a Discord direct message, and that Telegram still works.

## Asking another AI (GPT answered on the PC; chat card UNVERIFIED on Windows)

This is item 4 of the delivery order. Rules and limits: [OPENCLAW.md](OPENCLAW.md). The database is now schema v7.

It was tested with mocks, and once on Linux with the real OpenClaw web chat and the real Codex CLI 0.172.0 against a fake OpenAI server: Deny sent nothing, and Allow sent exactly the message on the card. The Claude and Gemini programs were only checked for tools against a fake server.

On the owner's PC on 2026-12-27, 276 tests passed and 4 were skipped. Two real messages without private data went directly through `core/ai_cli.py` to GPT with the owner's ChatGPT login. GPT answered both, and the second answer used the first message. This did not go through the bot or its card. The tool and the bot's rules are installed, and OpenClaw reports the plugin as enabled.

- [ ] Fill in `AI_PRIVATE_WORDS` in `.env`.
- [ ] Ask GPT something through the bot; confirm the card, the answer, and that a second message in the same chat needs no card.
- [ ] Claude and Gemini: install and log in first, after checking the plan and cost.

## Classroom and morning brief, round 3 (UNVERIFIED on Windows)

This is the last part of the first release (master plan §7.1). It was tested with mocks, and once end to end on Linux against a local fake Google server. It has never used a real Google account. Setup: [CLASSROOM.md](CLASSROOM.md).

- `python -m core.classroom connect` signs in with two read-only scopes. The refresh token is stored in `.env` only.
- The scheduler syncs every 30 minutes. A failed sync keeps the old tasks and shows the problem. The database is now schema v5.
- A rule-based morning brief is sent once a day at 07:00, or when the PC is first on before noon. `brief` shows it at any time. Settings: `[morning_brief]` in `config/alerts.toml`.
- A task due within 24 hours is announced once a day. Reminders repeat only in the last two hours. Previously they repeated every 15 minutes for up to 20 messages per task.
- `python -m core.startup on` starts the reminders at Windows sign-in; `off` stops that.
- Fixed: a failed Discord message stored the webhook URL in the database and the log. An owner who saw Discord failures before this fix should create a new webhook.

- [x] Back up `data/mastercontrol.db`, start the dashboard, and confirm old tasks remain after the v5 upgrade.
- [ ] Connect the school account and compare titles, Thai deadlines, and status with Classroom.
- [ ] `python -m core.startup on` was run on the owner's PC on 2026-12-25. Sign in to Windows again and confirm the today page shows no reminder warning.
- [ ] Confirm the morning brief arrives in Windows and Discord.

## Urgent message notices, trial (UNVERIFIED with LINE and Instagram)

`core/message_watch.py` reads the notifications that Windows is showing and announces urgent ones from the apps in `[messages]`. It is off by default and needs `requirements-messages.txt`. It never stores or sends message text. Microsoft documents this Windows feature for packaged apps only. Setup and limits: [MESSAGES.md](MESSAGES.md).

On 2026-12-25 the packages were installed on the owner's PC, and `python -m core.message_watch` read 25 notifications with sender and text from most apps, including Discord. No LINE or Instagram notification was present. `[messages]` is now on there.

- [ ] With a LINE notification on screen, run `python -m core.message_watch` and confirm it lists LINE with a readable sender and message.
- [ ] Enable `[messages]`, receive a LINE message with “ด่วน”, and confirm one notice within about a minute. Repeat with Instagram.

## Dashboard redesign (UNVERIFIED on Windows)

The single long page is now four Thai pages: today, machine, approvals, and system. Approval cards list concrete effects, and request text is shown as plain text. The dashboard needs Streamlit 1.52 or newer. The CPU value is now measured over 0.2 seconds because readings without an interval are unreliable inside Streamlit. AppTest covers the pages with a temporary database and mocked actions.

- [x] Open all four pages on the owner's PC; confirm Thai text is readable and no page shows an error. Verified 2026-12-26.
- [x] Confirm the telemetry button shows CPU, RAM, VRAM, and GPU temperature close to Task Manager and `nvidia-smi`. Compared with `nvidia-smi` and Windows counters on 2026-12-26.

## OpenClaw connector (UNVERIFIED on Windows)

`core/mcp_server.py` gives OpenClaw five read-only tools and five LOW tools for tasks and reminders. The locked example config and the test evidence are in [OPENCLAW.md](OPENCLAW.md). The §6.3 gate is PARTIAL: read-only use is proven only on Linux with a fake model.

Three LOW task tools change tasks. The owner approved `add_task` and `complete_task` on 2026-12-26, then asked the bot to delete a task, which nothing in MasterControl could do. `remove_task` and the dashboard command `remove task ID` were added for that. A removed task stays in the database as `cancelled`.

- [x] Add and finish a task with the real model. Verified 2026-12-26 on the owner's PC through the local Gateway, once each: "พรุ่งนี้ 2 ทุ่ม" was saved as the correct date and time, the right task was finished, and the audit log recorded both.
- [ ] Do the same from Telegram and compare with `/todo`.
- [x] Remove a task with the real model. Verified 2026-12-26 on the owner's PC through the local Gateway, once: a misspelled request removed the right task, and the audit log recorded it.
- [ ] Remove a task from Telegram and confirm it leaves `/todo`.
- [x] Open Chrome from Telegram. Verified 2026-12-26: the command ran only after Allow once, exited with 0, and a new Chrome process started.

Owner-PC check, 2026-12-25, OpenClaw 2026.9.8 (installed earlier through npm, with the owner's own approval plugin and Telegram):

- The connector was added to the existing config after a backup. `config validate` passed with one old plugin warning, and `mcp probe` listed 4 tools.
- The Gateway listened only on `127.0.0.1`, and Telegram stayed connected.
- The Gateway restarted, and Telegram and the approval plugin came back. Shortly after the start it used about 520 MB of RAM.
- The tools offered to the model were `gateway`, `presence`, `session_status`, and the plugin's `run_command`. The built-in shell and file tools were off.
- The owner's plugin now asks before every read outside its sandbox and before reading the clipboard, environment variables, or event logs. Its offline self-test passed 20 of 20 checks. The change takes effect at the next Gateway restart. Real approval through Telegram is not tested.
- No model has read MasterControl data on this PC yet.

`scripts/connect_freellmapi.py` switches the bot from a local model to FreeLLMAPI. It was tested end to end on Linux with OpenClaw 2026.9.8 and a fake FreeLLMAPI service, not with the real one.

- [ ] Run `python scripts/connect_freellmapi.py` and confirm the task count matches the dashboard.

- [ ] Ask for open tasks in Telegram and compare the answer with the dashboard. Partial, 2026-12-26: answers through the local Gateway were correct, but the model does not check again every time. `/todo` does not use a model and was correct 3 of 3 times. Telegram itself was not tested.
- [x] Find why the Gateway stopped answering for minutes. A CPU profile showed 98% of the time in OpenClaw's folder watcher. With `skills.load.watch` set to `false`, 88 of 88 health checks in five minutes answered within 0.07 seconds. See [OPENCLAW.md](OPENCLAW.md).
- [x] In Telegram, approve one harmless command and deny another; confirm that only the approved one ran. Verified 2026-12-26 on OpenClaw 2026.11.34: the approved file was created, and the log recorded that the denied command did not run.
- [ ] Confirm a request to use the built-in command tool is refused.
- [ ] Measure OpenClaw CPU and RAM use on Windows. On Linux it used about 1.1 GB of RAM while idle, so it must not stay on during games.

## CI
- Workflow: `.github/workflows/ci.yml`.
- Triggers: pull requests targeting `main`, and pushes to `main`.
- Runner: GitHub-hosted `windows-latest`, Python 3.12.
- Steps: install `requirements.txt`, run the isolated demo (`python -m scripts.demo`), then `ruff check .` and `pytest -q`.
- Tests use mocks; CI does not verify behavior on the owner's Windows PC. Target-machine behavior remains UNVERIFIED until the manual checks below are performed.

## Architecture and project decisions
- **The Grid** is the overall personal AI ecosystem. **MasterControl** is its central control plane and security authority; Agent Runtime components are subordinate workers, not authorities.
- All actions must follow: validate -> permission -> approval (when required) -> execute -> verify -> log. LLMs and Agents do not grant permissions or approve actions.
- **Skills (current implementation):** Skills are local Python extensions running in the same process as MasterControl. They are not an OS sandbox; capability declarations are permission metadata, not isolation. Skills remain opt-in. The Hybrid model (Markdown-only Instruction Skills and Markdown + TOML + Python Action Skills) is planned for Phase 4.6; it is not implemented yet. SKILL.md must never grant permissions or bypass the existing Security Core.
- **Phase 5 AI groundwork (PR #33 merged; CI verified):** the repository now has an AI Provider protocol, deterministic MockProvider, configuration-only stubs for Groq/Gemini/GitHub Models, ProviderRouter, strict Pydantic ActionProposal validation, Core-owned Skill proposal submission, and default private-field redaction. The provider stubs do not make API/network requests. Live provider clients, Budget Manager, completed L0–L3 routing, and AI Debate remain unimplemented. Provider terms, support, and quotas must be checked when implementation begins. Local LLM is not the default; any local option remains optional and off during gaming.
- **OpenClaw** is the first candidate for the daily interface and task routing, subject to the Phase 6 decision gate in the master plan (§6.3). The owner approved a read-only connector trial on 2026-12-25 and LOW task and reminder tools on 2026-12-26. Gaming Mode and questions to other AIs from chat, each with an approval card, are built. No other action tools are approved. MasterControl retains permission and execution authority.
- **Discord** is the owner's preferred channel for reminders, and later for chat and approvals through OpenClaw. Telegram is the backup. This replaces the separate Phase 7 bot. It is not the Agent Runtime. Existing notification checks in Phase 1 do not mean the planned command/approval bot is complete.
- BIOS-based Auto-Boot was dropped. Morning SITREP belongs to the planned Proactive Intelligence work in Phase 8; it is not recorded here as a completed feature.
- Gaming Lock, Gaming Mode 2.0, and Auto-Wingman were consolidated into the existing Mode Engine. Do not add any control of fans/MSI Center or interaction with game/anti-cheat processes.
- The Skill Framework (Phase 4) allows reviewed, explicitly enabled extensions without rewriting the core.

## Phase status

| Phase | Scope | Status |
|---|---|---|
| 1 | Foundation: database, permissions, approval, commands, notifications, dashboard | Partially verified on owner Windows PC (2026-11-07): Python environment, DB v4, dashboard launch, help/status/skills, and core task list/add; Windows toast and Discord delivery remain UNVERIFIED and other checks remain pending |
| 2 | Telemetry, Process Monitor, Gaming/Focus Mode Engine, mode sessions (schema v2) | Done in mocks; UNVERIFIED on the owner's Windows machine |
| 3 | Alert Engine: bedtime/deadline, VIP, snooze, vacation, scheduler, Notification Center (schema v3; task due_at and sender fields) | Partially verified on owner Windows PC (2026-11-07): basic core task listing/creation only; reminders, alert delivery, scheduler, snooze/ack, and vacation behavior remain UNVERIFIED |
| 4 | Skill Framework: opt-in loader, manifest validation, capability risk floors, command routing, approval dispatch, quick_note, task_list, brain_dump, daily_report | Code complete and CI verified; partially verified on owner Windows PC (2026-11-07): Ruff/pytest, registry load, and dashboard Skill visibility; full enable/run/disable, migration retention, filesystem protections, and approval/failure paths remain unverified |
| 4.5 | Reliability & Security | Implementation from PR #31/#32 is merged to main and CI verified; partially verified on owner Windows PC (2026-11-07): diagnostics only; action preview, audit, config recovery, and failure paths verified 2026-12-26 in throwaway copies |
| 5 | AI Provider & Intelligence: Provider Layer, Budget Manager, L0-L3 routing, AI Debate | Foundation merged in PR #33 and CI verified; live Provider clients, Budget Manager, full routing and AI Debate remain planned |
| 6 | Agent Manager & Runtime Gate: Agent/Sub-Agent lifecycle and conditional OpenClaw Decision Gate | Planned |
| 7 | Discord: reminders from MasterControl, then chat and approvals through OpenClaw | Reminders with a Telegram backup, and a setup script for chat and approvals, are built but not set up on the owner's PC |
| 8 | Proactive Intelligence: Task Engine, Morning SITREP, event/rule-based monitoring | Planned |
| 9 | The Grid Desktop Experience: tray, hotkey/overlay, Notification Center, privacy/provider/budget/agent controls, file intelligence | Planned |
| 10 | Ecosystem & Maintenance: versioning, compatibility, extension review, backup, recovery, and maintenance | Planned |

### Delivery order (owner decisions, 2026-12-26)

Phase numbers track historical scope only. The owner develops this project continuously, one real problem at a time, so the phases do not all have to be built. [Master plan §1.1](THE_GRID_MASTER_PLAN.md) holds the details. All four are built. None is fully checked on the owner's PC, and item 3 waits for the owner's Discord bot:

1. Reminders: separate deadlines from one-time reminders. Send to Discord, and to Telegram only when Discord fails. Send late reminders when the PC starts.
2. Gaming Mode from chat, with an approval card every time.
3. OpenClaw chat and approvals in Discord, with Telegram as the backup.
4. Let the bot ask Claude, GPT, or Gemini through a supported CLI or API. One approval covers one session with one AI. The bot never opens the owner's other chats.

MEDIUM actions need the owner's approval every time. HIGH actions also need the two-model review, which is **not implemented**, so keep HIGH actions off on new channels. CRITICAL remains denied. Phase 4.6–4.7, the Agent Manager, Budget Manager, and AI Debate are parked until the owner asks for them.

## Remaining real-machine checks

### Phase 1
- [x] Run `pytest -q`; confirm the dashboard opens. On 2026-11-07: 81 passed, 4 skipped; `app/dashboard.py` launched successfully on the owner's Windows PC.
- [ ] Confirm notifications arrive as a Windows toast and through the existing Discord notification path.
- [ ] Confirm any health endpoint binds to `127.0.0.1` only, or is removed.
- [x] Confirm `.env` is gitignored and no webhook URL is present in the repository. Checked across the history on 2026-12-26; only a dummy address in a test matched.

### Phase 2
- [x] Compare dashboard CPU/RAM/VRAM/GPU temperature values with Task Manager and `nvidia-smi`. Compared with `nvidia-smi` and Windows counters on 2026-12-26.
- [x] Confirm "gaming mode" initially performs dry-run only and leaves Notepad open. Verified 2026-12-26.
- [x] After approval, confirm Notepad closes, is verified gone, and is logged in `action_log` and `mode_sessions`. Verified 2026-12-26.
- [x] Confirm "restore mode" relaunches Notepad; entries without `restore_path` must be reported honestly. Verified 2026-12-26 after a fix.
- [x] Confirm adding Discord.exe or an anti-cheat process to the closeable list is rejected. Verified 2026-12-26: the entry is accepted with a warning, but the process is never listed for closing.

### Phase 3
- [x] Verify migration v1->v2->v3 on an existing database with data. Verified 2026-12-26.
- [ ] Set bedtime two minutes ahead and confirm toast + Discord notification. The Windows part was verified on 2026-12-26; Discord is not set up.
- [x] Set a task due in one hour and confirm Warning behavior repeats until acknowledged. Verified 2026-12-26; the repeat used a set clock.
- [x] Confirm snooze works and vacation mode silences bedtime reminders. Verified 2026-12-26.
- [x] Confirm only one scheduler instance runs and idle CPU use is near zero. Verified 2026-12-26.

### Phase 4.5 (CI verified; partial Windows verification)

Implementation landed in [PR #31 — diagnostics and action preview](https://github.com/firstnotoxic-beep/Master_Control/pull/31) and [PR #32 — audit timeline and config recovery](https://github.com/firstnotoxic-beep/Master_Control/pull/32); both PRs are merged to main and their Windows CI runs passed. The checks below still require owner-PC verification.

- [x] Run `python -m core.diagnostics check` on 2026-11-07. Result: WARN (database, schema v4, action_log probe, data/, and four manifests PASS; five optional Skill data directories WARN because they do not exist). Output reports `read_only=true` and `persistent_changes=false`; temporary probes are removed and the action-log probe is rolled back.
- [x] Verified 2026-12-26. On the owner's Windows PC, enable the built-in `task_list` Skill in a test checkout and run `python -m core.diagnostics preview task_list.list --db data/preview-test.db`. Expect `file_read`, `LOW`, `data/tasks/tasks.md`, and `approval_required: false`. Confirm `data/preview-test.db` is not created. Preview reads configuration and manifest metadata. The runtime validates the Python module when loading the Skill.
- [ ] Use the dashboard audit filters for date range, Skill, and result; confirm returned rows and the row limit are correct.
- [x] Create a config backup, then request and approve a HIGH-risk restore; confirm the current config is backed up before replacement, rollback is available, corrupt backups are rejected, and `.env` is never included. Verified 2026-12-26.
- [x] Verify expired approvals cannot be approved, a Skill crash is left failed and disabled, action-log write failure blocks Skill execution, and the fallback log refuses writes beyond its size limit without truncating prior evidence. Verified 2026-12-26.

### Phase 4
- [x] Run `pytest -q` and `ruff check .` on Python 3.12.10 with the existing dependencies on 2026-11-07: 81 passed, 4 skipped; Ruff reported all checks passed.
- [x] Verify schema migration v3->v4 preserves existing tasks, approvals, and action_log rows. Verified 2026-12-26.
- [x] Confirm no Skill loads unless listed in `config/skills.toml`; malformed manifests are skipped. Verified 2026-12-26.
- [ ] Review each Skill source before enabling; confirm capability floors are raised and logged.
- [x] Confirm MEDIUM+ Skill actions remain pending until explicit approval and are logged after verification. Verified 2026-12-26 with a HIGH test Skill.
- [ ] Confirm quick_note rejects traversal and writes only within `data/notes/`.
- [ ] Confirm brain_dump captures append-only timestamped notes only within `data/brain_dump/` and rejects symlink/junction/reparse escapes.
- [ ] Confirm brain_dump list/search behavior, input limits, empty-search rejection, and fail-closed action-log behavior.
- [ ] Confirm daily_report reads tasks, date-matched brain_dump notes, and action_log without modifying source data; missing/empty sources show no data.
- [ ] Confirm daily_report date validation, one-report-per-date overwrite behavior, path/reparse protection, and fail-closed action-log behavior.
- [ ] Verify the dashboard lists capability/risk summaries, last errors, and enable/disable controls. Partial check only: the owner confirmed all four built-in Skills appear installed and disabled by default; full controls and error-state behavior remain unverified.
- [ ] Test enable/disable persistence across dashboard restart.
- [ ] Confirm Python Skill code is treated as trusted local code, not an OS sandbox.


### Phase 5 (AI Provider groundwork merged; feature work incomplete)

- [x] PR #33 merged to main: Provider protocol, deterministic MockProvider, configuration-only provider stubs, ProviderRouter, strict ActionProposal schema, Core-owned Skill proposal routing, and default private-field redaction.
- [x] PR #33 reports successful Windows CI run #61 (Ruff + pytest); tests use MockProvider and do not make live API requests.
- [ ] Implement and test a real Provider client only after checking the current API terms, free quota, privacy policy, timeout behavior, and secret handling.
- [ ] Implement Provider usage tracking and Budget Manager with per-provider limits, concurrency reservation, and hard stop.
- [ ] Complete Core-owned L0-L3 routing and bounded AI Debate; neither may approve or execute around the Security Core.
- [ ] Verify live API behavior separately from mock/CI tests. Do not put real API keys in repository files or test fixtures.

## Open questions / prerequisites
- Before giving OpenClaw any MEDIUM or higher tool: inspect its installed version, configuration, enabled tools/plugins/hooks, and all routes that could bypass MasterControl. This status document authorizes no new tool.
- Confirm the Python version on the target machine (the project baseline is Python 3.11+).
