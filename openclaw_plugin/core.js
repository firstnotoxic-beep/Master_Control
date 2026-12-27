// เรียกโมดูล Python ของ MasterControl ด้วยคำสั่งตายตัว แล้วอ่านคำตอบ JSON หนึ่งบรรทัด
'use strict';
const { execFile } = require('node:child_process');
const path = require('node:path');

function defaultPython(root) {
  return process.platform === 'win32'
    ? path.join(root, '.venv', 'Scripts', 'python.exe')
    : path.join(root, '.venv', 'bin', 'python');
}

/**
 * Run one core module. Text from the model goes only through stdin, as JSON.
 * The folder comes from the config because OpenClaw runs plugins from a temporary copy.
 */
function runCore(config, module, args, input, timeout) {
  const extra = config.db ? ['--db', config.db] : [];
  return new Promise((resolve, reject) => {
    if (!config.root) throw new Error('set "root" in the plugin config');
    const child = execFile(
      config.python || defaultPython(config.root),
      ['-m', module, ...args, ...extra],
      { cwd: config.root, windowsHide: true, timeout },
      (_error, stdout) => {
        let answer;
        try {
          answer = JSON.parse(stdout);
        } catch {
          reject(new Error('MasterControl did not answer'));
          return;
        }
        if (answer.error) reject(new Error(answer.error));
        else resolve(answer);
      },
    );
    if (input !== undefined) {
      child.stdin.on('error', () => {});
      child.stdin.end(JSON.stringify(input));
    }
  });
}

function textResult(text) {
  return { content: [{ type: 'text', text }], details: {} };
}

module.exports = { runCore, textResult };
