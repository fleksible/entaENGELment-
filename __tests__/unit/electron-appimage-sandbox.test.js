const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const builder = require.resolve('electron-builder');
const appBuilder = require.resolve('app-builder-lib', { paths: [path.dirname(builder)] });
const appImageUtil = path.join(path.dirname(appBuilder), 'targets/appimage/appImageUtil.js');

// Generate the launcher in plain Node, as electron-builder itself does. Jest's
// module sandbox cannot require() ESM-only dependencies (plist >= 5) before
// Node 24.9, and it would hide Node globals the packager relies on.
function generateAppRunScript(options) {
  const result = spawnSync(process.execPath, ['--eval', `
    const { generateAppRunScript } = require(process.argv[1]);
    process.stdout.write(generateAppRunScript(JSON.parse(process.argv[2])));
  `, appImageUtil, JSON.stringify(options)], { encoding: 'utf8' });
  if (result.status !== 0) throw new Error(`AppRun generation failed: ${result.stderr}`);
  return result.stdout;
}

describe('AppImage launcher preserves the renderer sandbox', () => {
  test.each([1, 127])('failed namespace probe (%i) never adds --no-sandbox', code => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'enta-apprun-'));
    try {
      const bin = path.join(dir, 'bin');
      fs.mkdirSync(bin);
      fs.writeFileSync(path.join(bin, 'unshare'), `#!/bin/sh\nexit ${code}\n`, { mode: 0o755 });
      fs.writeFileSync(path.join(dir, 'probe'), '#!/usr/bin/env node\nrequire("node:fs").writeFileSync(process.env.ENTA_ARGV_LOG, JSON.stringify(process.argv.slice(2)));\n', { mode: 0o755 });
      const launcher = path.join(dir, 'AppRun');
      fs.writeFileSync(launcher, generateAppRunScript({
        DesktopFileName: 'probe.desktop', ExecutableName: 'probe',
        ProductName: 'probe', ProductFilename: 'probe', ResourceName: 'probe',
      }), { mode: 0o755 });
      const args = ['--example=with space', 'literal;$(not-a-command)'];
      const record = path.join(dir, 'argv.json');
      const result = spawnSync('bash', [launcher, ...args], {
        encoding: 'utf8', env: {
          ...process.env, APPDIR: dir, APPIMAGE: '', APPIMAGE_EXIT_AFTER_INSTALL: '',
          ENTA_ARGV_LOG: record, PATH: bin + path.delimiter + process.env.PATH,
        },
      });
      expect(result.status).toBe(0);
      expect(JSON.parse(fs.readFileSync(record, 'utf8'))).toEqual(args);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });
});
