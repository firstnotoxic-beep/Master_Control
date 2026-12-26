// ปลั๊กอิน OpenClaw: ขอเปิด Gaming Mode จากแชต โดยเจ้าของต้องกด Allow บนการ์ดทุกครั้ง
'use strict';
const { execFile } = require('node:child_process');
const path = require('node:path');

const TOOL = 'gaming_mode';

function defaultPython(root) {
  return process.platform === 'win32'
    ? path.join(root, '.venv', 'Scripts', 'python.exe')
    : path.join(root, '.venv', 'bin', 'python');
}

/**
 * Run core.chat_mode with fixed arguments. Its answer is one line of JSON.
 * The folder comes from the config because OpenClaw runs plugins from a temporary copy.
 */
function chatMode(config, ...args) {
  const extra = config.db ? ['--db', config.db] : [];
  return new Promise((resolve, reject) => {
    if (!config.root) throw new Error('set "root" in the plugin config');
    execFile(
      config.python || defaultPython(config.root),
      ['-m', 'core.chat_mode', ...args, ...extra],
      { cwd: config.root, windowsHide: true, timeout: 30000 },
      (error, stdout) => {
        try {
          const answer = JSON.parse(stdout);
          if (answer.error) reject(new Error(answer.error));
          else resolve(answer);
        } catch {
          reject(new Error('MasterControl did not answer'));
        }
      },
    );
  });
}

module.exports = {
  id: 'mastercontrol-gaming',
  name: 'MasterControl Gaming Mode',
  register(api) {
    const config = api.pluginConfig || {};
    // Tool calls that the owner allowed on the card. Each one works once.
    const allowed = new Map();

    api.registerTool({
      name: TOOL,
      label: 'Gaming Mode',
      description:
        "Ask to start Gaming Mode on the owner's PC, only when the owner's own message asks for it. " +
        'The owner sees the list of programs that will close and must press Allow. ' +
        'You go offline shortly after, until the owner restores the PC at its dashboard.',
      parameters: { type: 'object', additionalProperties: false, properties: {} },
      async execute(toolCallId) {
        const approvalId = allowed.get(toolCallId);
        allowed.delete(toolCallId);
        let text = 'BLOCKED: the owner did not allow this. Do not retry.';
        if (approvalId !== undefined) {
          try {
            await chatMode(config, 'approve', String(approvalId));
            text =
              'Approved, not finished yet. MasterControl starts within about one minute and sends ' +
              'the result as a separate notice. Tell the owner to restore from the dashboard at the PC.';
          } catch (error) {
            text = `Gaming Mode did not start: ${error.message}`;
          }
        }
        return { content: [{ type: 'text', text }], details: {} };
      },
    });

    api.on(
      'before_tool_call',
      async (event) => {
        if (event.toolName !== TOOL) return undefined;
        if (!event.toolCallId) return { block: true, blockReason: 'Gaming Mode needs a tool call id' };
        let plan;
        try {
          plan = await chatMode(config, 'plan');
        } catch (error) {
          return { block: true, blockReason: `Gaming Mode did not start: ${error.message}` };
        }
        return {
          requireApproval: {
            title: '[MEDIUM] ขออนุมัติ: เปิด Gaming Mode',
            description: plan.card,
            severity: 'warning',
            timeoutMs: 300000,
            allowedDecisions: ['allow-once', 'deny'],
            onResolution: async (decision) => {
              if (decision === 'allow-once') {
                allowed.set(event.toolCallId, plan.approval_id);
                return;
              }
              await chatMode(config, 'cancel', String(plan.approval_id)).catch(() => {});
            },
          },
        };
      },
      { priority: 900 },
    );
  },
};
