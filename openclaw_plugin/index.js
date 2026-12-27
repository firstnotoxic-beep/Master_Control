// ปลั๊กอิน OpenClaw: ขอเปิด Gaming Mode และขอถาม AI ตัวอื่น โดยเจ้าของต้องกด Allow บนการ์ด
'use strict';
const registerAskAi = require('./ask_ai.js');
const { runCore, textResult } = require('./core.js');

const TOOL = 'gaming_mode';

function chatMode(config, ...args) {
  return runCore(config, 'core.chat_mode', args, undefined, 30000);
}

module.exports = {
  id: 'mastercontrol-gaming',
  name: 'MasterControl Actions',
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
        return textResult(text);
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

    api.on('before_tool_call', registerAskAi(api, config), { priority: 900 });
  },
};
