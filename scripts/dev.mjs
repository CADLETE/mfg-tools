#!/usr/bin/env node
// Starts the analysis API (port 8000) and the web app (port 5173) together. Ctrl+C stops both.
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const api = join(root, 'services/analysis');
const uvicorn = join(api, '.venv/bin/uvicorn');

if (!existsSync(uvicorn)) {
  console.error(
    'Python environment missing. Run:\n' +
      '  cd services/analysis && python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt',
  );
  process.exit(1);
}

const procs = [
  spawn(uvicorn, ['app.main:create_app', '--factory', '--host', '127.0.0.1', '--port', '8000', '--reload'], { cwd: api, stdio: 'inherit' }),
  spawn('npm', ['run', 'dev', '--workspace', '@cadlete/web'], { cwd: root, stdio: 'inherit' }),
];

const stop = () => procs.forEach((p) => p.kill('SIGTERM'));
process.on('SIGINT', stop);
process.on('SIGTERM', stop);
procs.forEach((p) => p.on('exit', (code) => { if (code) { stop(); process.exitCode = code; } }));
