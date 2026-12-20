import { existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';

const desktopRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const repositoryRoot = resolve(desktopRoot, '..', '..');
const backendRoot = resolve(repositoryRoot, 'services', 'backend');
const defaultPython = process.platform === 'win32'
  ? resolve(backendRoot, '.venv', 'Scripts', 'python.exe')
  : resolve(backendRoot, '.venv', 'bin', 'python');
const python = process.env.S04_PYTHON || defaultPython;

if (!existsSync(python)) {
  console.error('S04 Python environment is missing. Create services/backend/.venv and install requirements.lock, or set S04_PYTHON.');
  process.exit(1);
}

const child = spawn(python, [resolve(backendRoot, 'tools', 's04_dev_supervisor.py')], {
  cwd: repositoryRoot,
  env: process.env,
  stdio: 'inherit',
});

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => child.kill(signal));
}

child.on('error', (error) => {
  console.error(`Could not start the S04 development supervisor: ${error.message}`);
  process.exitCode = 1;
});
child.on('exit', (code, signal) => {
  process.exitCode = signal ? 1 : (code ?? 1);
});
