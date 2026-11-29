import { fileURLToPath } from 'node:url';
import { defineConfig } from '@playwright/test';

const cwd = fileURLToPath(new URL('../Backend/', import.meta.url));
const python = process.env.REPLAY_TEST_PYTHON || (process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');
function server(port, mode = '') {
  return {
    command: `"${python}" tests/serve_replay_browser.py --port ${port} ${mode}`,
    cwd, url: `http://127.0.0.1:${port}/api/v1/replay/config`, reuseExistingServer: false, timeout: 15_000,
    stderr: 'pipe', stdout: 'ignore',
  };
}
export default defineConfig({
  testDir: './OfflineReplay/tests', testMatch: '**/*.spec.js', workers: 1, reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:5190', browserName: 'chromium', viewport: { width: 1440, height: 900 }, screenshot: 'only-on-failure' },
  webServer: [server(5190), server(5191, '--preview')],
});
