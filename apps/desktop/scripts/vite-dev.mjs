import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';

const desktopRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const viteCli = resolve(desktopRoot, 'node_modules', 'vite', 'bin', 'vite.js');
const environment = { ...process.env };
for (const name of Object.keys(environment)) {
  if (name.startsWith('S04_') || name.startsWith('S02_TEST_AUTH_') || name === 'S02_AUTH_MODE') {
    delete environment[name];
  }
}

const child = spawn(process.execPath, [viteCli, '--host', '127.0.0.1', '--port', '1420', '--strictPort'], {
  cwd: desktopRoot,
  env: environment,
  stdio: 'inherit',
});

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => child.kill(signal));
}

child.on('error', (error) => {
  console.error(`Could not start Vite: ${error.message}`);
  process.exitCode = 1;
});
child.on('exit', (code, signal) => {
  process.exitCode = signal ? 1 : (code ?? 1);
});
