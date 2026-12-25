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

`mcp probe` works only while the Gateway is stopped.

`gatewayPolicy` does not limit native Codex tools or programs that a CLI harness runs. During the trial, use only a normal API model provider. Do not enable Windows node mode, extra plugins, or chat channels.

## Stop OpenClaw while gaming

Run the Gateway as a background service (`openclaw gateway install`). Then add this to `config/modes.toml` with the real path from `where.exe openclaw`:

```toml
[openclaw]
command = "C:\\Users\\YOUR_NAME\\AppData\\Roaming\\npm\\openclaw.cmd"
port = 18789
```

After approval, Gaming Mode runs `openclaw gateway stop --force` and checks that the port closed. Restoring the session starts the service again. MasterControl never kills `node.exe`, because other programs use it. This is untested with a real service, and a Gateway installed by Windows Hub may not respond to these commands.

While OpenClaw is stopped, `python -m core.scheduler` still sends reminders to Windows and Discord.

## Decision gate (master plan §6.3): PARTIAL

Tested on 2026-12-25 with OpenClaw 2026.12.20 on Linux, sample data, and a scripted fake model:

| Check | Default config | Locked config |
|---|---|---|
| Read tasks through MasterControl | Works | Works |
| Model calls `exec` | **Command ran without a prompt** | Blocked |
| Model calls `exec` through `dispatch_action` | Not tested | Blocked |

Not tested: Windows, a real model, the Control UI, plugins, CPU/RAM use while idle or gaming, updates, and rollback. Do not add action tools until these pass.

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
