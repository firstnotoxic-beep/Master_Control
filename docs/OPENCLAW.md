<!-- วิธีต่อ OpenClaw กับ MasterControl ให้อ่านข้อมูล จัดการงาน และตั้งเตือน -->
# OpenClaw integration (trial)

OpenClaw is the chat window. MasterControl keeps its own permissions, approvals, and audit log. The owner approves MasterControl requests in its dashboard, except Gaming Mode and questions to other AIs, which use a chat card. OpenClaw's own `run_command` is approved in Telegram, outside MasterControl.

## What OpenClaw can do

`python -m core.mcp_server` is a local MCP server over stdio. It opens no network port. The read tools open the database read-only.

| Tool | Returns |
|---|---|
| `list_open_tasks` | Unfinished tasks and deadlines, including Classroom work and links once connected |
| `list_reminders` | One-time reminders that have not been sent |
| `list_active_alerts` | Alerts. Text of alerts that may quote private messages is hidden |
| `list_pending_approvals` | Action name, risk, and time. Request contents are not included |
| `get_machine_status` | CPU, RAM, and GPU values. Program names are not included |

Five more tools change tasks and reminders. All are LOW risk, so they run without an approval card:

| Tool | Does |
|---|---|
| `add_task` | Adds one task with an optional local deadline. A past or unclear deadline is refused. The same open task is not added twice |
| `complete_task` | Marks one task as done. The id and the text must both match an open task |
| `remove_task` | Takes one task off the list, with the same check. The row stays in the database as `cancelled` |
| `add_reminder` | Sets one notice at an exact local time. A past or unclear time is refused, and a repeated call adds nothing |
| `cancel_reminder` | Cancels one waiting reminder. The id and the text must both match |

Every change is read back and written to the audit log with the actor `openclaw`. If one of these actions is ever raised to MEDIUM, its tool refuses to run. The model decides when to call these tools, so a wrong request can still change a task or reminder by mistake. Check tasks with `/todo`.

A deadline is when the work is due. By default the first notice comes up to 24 hours before, then every 15 minutes in the last two hours. A reminder is sent once, at its own time.

No tool can erase a task from the database, or request or approve an action. Results go to the model that OpenClaw uses, so **a cloud model receives the task and reminder text**. Reads are not written to the audit log.

## Lock OpenClaw first

By default, OpenClaw can run commands on its host without asking, which bypasses MasterControl. `config/openclaw.example.json` stops this:

- `gatewayPolicy.allow` is a hard limit that lists only the ten tools above.
- `deny`, `exec`, and `elevated` turn off shell, file, browser, and automation tools.
- `bind: loopback` keeps the Gateway on this PC.

Merge it into an existing `openclaw.json`; do not overwrite that file. Replace both `CHANGE_ME` paths, then run:

```powershell
openclaw config validate
openclaw mcp probe mastercontrol
openclaw security audit
```

On OpenClaw 2026.12.20 (Linux), `mcp probe` worked only while the Gateway was stopped. On 2026.9.8 (the owner's PC), it also worked while the Gateway was running.

### The owner's existing setup

The owner's PC has OpenClaw 2026.9.8 with Telegram and an approval plugin that adds its own `run_command` tool. Do not apply the whole example there: its `gatewayPolicy.allow` list leaves out `run_command`. Only the `mcp.servers.mastercontrol` entry was added, with `mastercontrol__*` next to `run_command` in `tools.alsoAllow`. The built-in shell and file tools were already denied.

Known limits of that setup:

- `run_command` does not go through MasterControl permissions or its audit log.
- Only the date, the current folder, and plain file or folder reads inside its sandbox run without approval. Before 2026-12-25, reads elsewhere, the clipboard, and environment variables also ran without asking.

### Fixes on the owner's PC, 2026-12-26

OpenClaw had updated itself to 2026.11.34. Its Gateway then stopped answering for minutes and used a full CPU core. A CPU profile showed 98% of the time in its folder watcher. Setting `skills.load.watch` to `false` in `openclaw.json` stopped this. New or changed skills now need a Gateway restart.

A small local plugin in `~/.openclaw/extensions/mastercontrol-todo` adds `/todo`. It calls `list_open_tasks` directly, so the list does not go to a model. It is not in this repository. The bot's own `AGENTS.md` now tells it to check tasks before every answer and to refuse personal files while a cloud model is in use. These two rules depend on the model and are not a security boundary.

The Gateway needs one to three minutes after a restart before it answers normally. Do not interrupt `openclaw gateway restart`; doing so left the Gateway stopped.

The approval plugin loaded its risk classifier from a folder next to its own. OpenClaw 2026.11.34 runs plugins from a temporary copy, so the file was missing and every command was rated HIGH. The classifier is now also copied into the plugin folder as `classifier.js`. If `risk-classifier/index.js` changes, copy it again.

The owner's `openclaw.json` now has a `gatewayPolicy.allow` list. It was added some time after the update; what added it is not known. A new MasterControl tool stays hidden from the bot until its name is added there and the Gateway restarts.

### Use FreeLLMAPI instead of a local model

A local model holds RAM and GPU memory while the PC is in use. [FreeLLMAPI](https://freellmapi.co) runs on the PC and forwards requests to free cloud services. **Chat text, task lists, and tool results then leave the PC.** Enable only providers whose data terms are acceptable. Google's free Gemini tier, for example, uses content to improve its products.

1. Open FreeLLMAPI and copy the Unified API key from its Keys page.
2. Run `python scripts/connect_freellmapi.py`. The default port is 31415, which the Windows app uses. Add `--port 3001` for a server that uses the older port. The key is typed into a hidden prompt.

The script checks the key, backs up `openclaw.json`, saves the key in OpenClaw's own key store, changes the model, restarts the Gateway, and asks one test question. It keeps the local model selectable. It turns off tool search, which costs extra requests, and removes the `gateway` administration tool from the bot. To undo it, copy the `openclaw.json.pre-freellmapi-*` backup over `openclaw.json` and restart the Gateway.

`gatewayPolicy` does not limit native Codex tools or programs that a CLI harness runs. During the trial, use only a normal API model provider. Do not enable Windows node mode or extra plugins. Add a chat channel only when the owner agrees; Telegram is in use now.

## Stop OpenClaw while gaming

Run the Gateway as a background service (`openclaw gateway install`). Then add this to `config/modes.toml` with the real path from `where.exe openclaw`:

```toml
[openclaw]
command = "C:\\Users\\YOUR_NAME\\AppData\\Roaming\\npm\\openclaw.cmd"
port = 18789
```

After approval, Gaming Mode runs `openclaw gateway stop --force` and checks that the port closed. Restoring the session starts the service again. MasterControl never kills `node.exe`, because other programs use it. On the owner's PC on 2026-12-26, stopping took 18 seconds and starting took 66. A Gateway installed by Windows Hub may not respond to these commands.

This does not stop a local model server such as Ollama, which can hold GPU memory. Stop it separately before a game.

While OpenClaw is stopped, `python -m core.scheduler` still sends reminders to Windows and Discord.

### Start Gaming Mode from chat

The plugin in `openclaw_plugin/` adds one tool, `gaming_mode`. It takes no input, so the model cannot choose which programs close.

1. The owner asks the bot. MasterControl plans from `config/modes.toml` and saves a pending request.
2. A card lists every program that will close. The owner presses Allow or Deny. No answer in five minutes cancels it.
3. The scheduler applies the allowed plan within about a minute and sends the result to Windows and Discord. OpenClaw cannot do this itself, because it is one of the programs that stop.
4. Restore from the dashboard at the PC.

The request is refused if the scheduler is not running, if nothing would close, or if the list does not fit on the card. An approval older than five minutes is not used, for example after the PC slept. The program names are not sent to the model.

To install it, merge this into `openclaw.json`, add `gaming_mode` and `ask_ai` to `gatewayPolicy.allow` and `alsoAllow`, add `mastercontrol-gaming` to `plugins.allow` if that list exists, and restart the Gateway:

```json
"plugins": {
  "load": { "paths": ["C:\\CHANGE_ME\\Master_Control\\openclaw_plugin"] },
  "entries": {
    "mastercontrol-gaming": { "enabled": true, "config": { "root": "C:\\CHANGE_ME\\Master_Control" } }
  }
}
```

`root` is required because OpenClaw runs plugins from a temporary copy.

### Ask another AI

The same plugin adds `ask_ai`. It sends text to GPT, Claude, or Gemini through that company's own command-line program and the owner's existing login. It does not click in a chat window.

- One card covers one chat with one AI, for at most 10 messages or 30 minutes. The card shows the whole first message. Continuing later needs a new card.
- The bot can continue only chats that it started. It never lists or opens the owner's other chats.
- The first message starts with `[MasterControl]` and introduces the bot. No file can be attached.
- Every message and answer is stored in the database and sent to the owner's phone channel, when one is set up. The bot is also told to show both in the chat.
- Messages that contain an email address, a long number, a user folder path, a key, or a word from `AI_PRIVATE_WORDS` in `.env` are refused. This is a filter, not a guarantee: put real names and the school there.
- The other AI gets no tools. This was checked with the real programs against a fake server: Codex CLI 0.172.0 offers its model only a way to ask a question back, and Claude Code and Gemini CLI offer nothing.
- API keys are removed from the program's environment, and GPT is refused unless Codex is logged in with ChatGPT. This keeps the use inside the owner's plan. It still uses that plan's quota.
- Gemini also sees the Windows account name, because its program names a folder inside the user's home. The card says so.

GPT needs Codex CLI with a ChatGPT login. Claude and Gemini need their programs installed and logged in by the owner. Check plan and cost first. Program updates can change these options, so repeat the tool check after a large update.

## Decision gate (master plan §6.3): PARTIAL

Tested on 2026-12-25 with OpenClaw 2026.12.20 on Linux, sample data, and a scripted fake model:

| Check | Default config | Locked config |
|---|---|---|
| Read tasks through MasterControl | Works | Works |
| Model calls `exec` | **Command ran without a prompt** | Blocked |
| Model calls `exec` through `dispatch_action` | Not tested | Blocked |

Not tested in that run: Windows, a real model, the Control UI, plugins, CPU/RAM use while idle or gaming, updates, and rollback. Do not add MEDIUM or higher action tools until these pass. On 2026-12-26 the owner approved the LOW task tools as an exception. Gaming Mode and `ask_ai` are the only MEDIUM actions from chat. Gaming Mode needs a card every time, and `ask_ai` needs one per chat session.

## Target: one window on PC, phone, and tablet

The owner wants OpenClaw to be the daily window on every device, including approvals. Telegram is used now. Discord becomes the main channel after the owner creates a bot and runs `scripts/connect_discord.py`; see [DISCORD.md](DISCORD.md). Telegram stays as the backup. MasterControl stays in the background, and its dashboard is the fallback.

An approval prototype was tested on 2026-12-25 with the same OpenClaw version, a fake tool, and a fake model. It is not in this repository.

| Check | Result |
|---|---|
| Approve in chat at phone size (412 px browser) | Tool ran once |
| Deny in chat at tablet size (1280 px browser) | Tool did not run |
| Second connected device | Saw the same request; it closed after the decision |
| Request says Notepad, model asks for `chrome.exe` | The card showed `chrome.exe` |
| No approval device connected | Blocked |
| Approval plugin did not load, plain tool | **Tool ran without approval** |
| Approval plugin missing, tool requires proof | Refused |

Rules for a real version:

1. OpenClaw must not be the only gate. MasterControl refuses an action without a single-use proof bound to the exact parameters. The plugin adds that proof, and OpenClaw releases it only after approval.
2. The card text comes from the real parameters, never from the model.
3. Offer only "Allow once" and "Deny".

Open problems:

- The Gateway used about 1.1 GB of RAM while idle on Linux with only three plugins loaded, and about 1.7 GB or more just after startup. This breaks the near-zero rule while gaming, so the Gateway must stop during games. The owner has no second computer, so Gaming Mode stops it (see below).
- Phones and tablets work only while the Gateway host is on.
- Not tested: the Android app, Samsung devices, Tailscale, request expiry, and any attempt to steal the proof key.
