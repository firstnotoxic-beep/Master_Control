<!-- วิธีต่อ OpenClaw กับ MasterControl แบบอ่านอย่างเดียว -->
# OpenClaw integration (read-only trial)

OpenClaw is the chat window. MasterControl keeps permissions, approvals, and the audit log. The owner approves requests only in the MasterControl dashboard.

## What OpenClaw can read

`python -m core.mcp_server` is a local MCP server over stdio. It opens no network port, and SQLite opens its database read-only.

| Tool | Returns |
|---|---|
| `list_open_tasks` | Unfinished tasks and deadlines, including Classroom work and links once connected |
| `list_active_alerts` | Alerts. Text of alerts that may quote private messages is hidden |
| `list_pending_approvals` | Action name, risk, and time. Request contents are not included |
| `get_machine_status` | CPU, RAM, and GPU values. Program names are not included |

No tool can change, request, or approve anything. Results go to the model that OpenClaw uses, so **a cloud model receives the task descriptions**. Reads are not written to the audit log.

## Lock OpenClaw first

By default, OpenClaw can run commands on its host without asking, which bypasses MasterControl. `config/openclaw.example.json` stops this:

- `gatewayPolicy.allow` is a hard limit that lists only the four tools above.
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

The owner's PC has OpenClaw 2026.9.8 with Telegram and an approval plugin that adds its own `run_command` tool. Do not apply the whole example there: its `gatewayPolicy.allow` list leaves out `run_command`. Only the `mcp.servers.mastercontrol` entry was added, with `mastercontrol__*` next to `run_command` in `tools.alsoAllow`. The built-in shell and file tools were already denied. After the update to 2026.11.34, `gatewayPolicy` became available and was added with `run_command` in the list (see the decision gate below).

Known limits of that setup:

- `run_command` does not go through MasterControl permissions or its audit log.
- Only the date, the current folder, and plain file or folder reads inside its sandbox run without approval. Before 2026-12-25, reads elsewhere, the clipboard, and environment variables also ran without asking.

### Fixes on the owner's PC, 2026-12-26

OpenClaw had been updated from 2026.9.8 to 2026.11.34 the evening before. Its update reports do not say who started the update; automatic updates are off by default and are not turned on in this setup. Its Gateway then stopped answering for minutes and used a full CPU core. A CPU profile showed 98% of the time in its folder watcher. Setting `skills.load.watch` to `false` in `openclaw.json` stopped this. New or changed skills now need a Gateway restart.

A small local plugin in `~/.openclaw/extensions/mastercontrol-todo` adds `/todo`. It calls `list_open_tasks` directly, so the list does not go to a model. It is not in this repository. The bot's own `AGENTS.md` now tells it to check tasks before every answer and to refuse personal files while a cloud model is in use. These two rules depend on the model and are not a security boundary.

The Gateway needs one to three minutes after a restart before it answers normally. Do not interrupt `openclaw gateway restart`; doing so left the Gateway stopped.

### Use FreeLLMAPI instead of a local model

A local model holds RAM and GPU memory while the PC is in use. [FreeLLMAPI](https://freellmapi.co) runs on the PC and forwards requests to free cloud services. **Chat text, task lists, and tool results then leave the PC.** Enable only providers whose data terms are acceptable. Google's free Gemini tier, for example, uses content to improve its products.

1. Open FreeLLMAPI and copy the Unified API key from its Keys page.
2. Run `python scripts/connect_freellmapi.py`. Add `--port` if the app does not use 3001. The key is typed into a hidden prompt.

The script checks the key, backs up `openclaw.json`, saves the key in OpenClaw's own key store, changes the model, restarts the Gateway, and asks one test question. It keeps the local model selectable. It turns off tool search, which costs extra requests, and removes the `gateway` administration tool from the bot. To undo it, copy the `openclaw.json.pre-freellmapi-*` backup over `openclaw.json` and restart the Gateway.

`gatewayPolicy` does not limit native Codex tools or programs that a CLI harness runs. During the trial, use only a normal API model provider. Do not enable Windows node mode, extra plugins, or chat channels.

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

## Decision gate (master plan §6.3): PARTIAL

Tested on 2026-12-25 with OpenClaw 2026.12.20 on Linux, sample data, and a scripted fake model:

| Check | Default config | Locked config |
|---|---|---|
| Read tasks through MasterControl | Works | Works |
| Model calls `exec` | **Command ran without a prompt** | Blocked |
| Model calls `exec` through `dispatch_action` | Not tested | Blocked |

### Windows, 2026-12-26

Tested on the owner's PC with OpenClaw 2026.11.34. A separate Gateway used the owner's tool rules and approval plugin, sample data, and scripted models. The owner's bot was not used for these tests.

| Check | Result |
|---|---|
| A chosen model is the one used; a model outside the list is refused | Passed |
| Free quota runs out | One request, then a clear error. The second provider got no request |
| Model service returns 503, broken data, or drops the connection | Stopped after 5 to 8 requests and 71 to 92 seconds. The second provider got no request |
| Model never answers | Gave up after 5 tries, 87 seconds with a 15-second limit. The CLI's own `--timeout` did not stop it earlier |
| Next question after all these failures | Answered in 8 seconds |
| `/todo` while the quota is used up | Worked without a model request |
| Model calls `exec`, `write`, `read`, `process`, `gateway`, `cron`, `web_fetch`, `sessions_list`, `dispatch_action` | All refused as unknown tools |
| `run_command` deletes a file, or reads outside its sandbox, with nobody to approve | Not run |
| Tools offered before `gatewayPolicy` | The five expected tools plus `presence` and `session_status` |
| Tools offered with `gatewayPolicy` | Only the five expected tools |

After a quota error, OpenClaw stops using that provider for about 10 minutes.

`tools.gatewayPolicy` with those five tools and a six-entry `plugins.allow` were then added to the owner's bot. After the restart, `/todo` and a real model gave the same task count, and Telegram reported connected. The old file is `openclaw.json.pre-gate-20261226`.

| Owner's bot | CPU | RAM in use | RAM committed |
|---|---|---|---|
| Idle for hours, before the change, 60 s | 0.5% of one core | 127 MB | 1,558 MB |
| Idle, minutes after the restart, 60 s | 5.1% of one core | 449 MB | 1,760 MB |
| While the owner played a game, before the change, 100 s | 22% of one core, 1.4% of the PC | 472 MB | 1,895 MB |

The first two rows are not a before-and-after comparison, because memory in use falls while the bot is idle. No memory saving from `plugins.allow` was shown.

| Gate | Result | Reason |
|---|---|---|
| Security Boundary | PARTIAL | `run_command` still bypasses MasterControl |
| Tool Isolation | PASS | Tools outside the allowlist were refused |
| Permission & Approval | FAIL for actions | `run_command` approvals and results are not in MasterControl's log |
| Provider & Privacy | PARTIAL | OpenClaw never switched provider, but FreeLLMAPI's `auto` model picks the cloud service itself |
| Reliability | PASS | Recovered from every tested failure. Cancelling a running answer was not tested |
| Resource | PARTIAL | Acceptable only because Gaming Mode stops the Gateway |
| Maintenance | PARTIAL | Going back to an older OpenClaw version was not tested |

The overall result stays **PARTIAL**: read-only use is allowed, and action tools stay off.

Open security items from `openclaw security audit`:

- `openclaw.json`, the credentials folder, and the bot's login database can be changed by the `CodexSandboxUsers` Windows group and read by every account on the PC.
- Node.js 24.18.0 lacks the December 2026 security fixes. The audit asks for 24.24.0 or newer.

Not tested: the Control UI, approval through Telegram, and version rollback.

## Target: one window on PC, phone, and tablet

The owner wants OpenClaw to be the daily window on every device, including approvals. MasterControl stays in the background, and its dashboard is the fallback.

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
