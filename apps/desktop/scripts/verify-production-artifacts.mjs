import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const desktopRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const frontendRoot = resolve(desktopRoot, 'dist');
const includeNative = process.argv.includes('--native');
const forbiddenMarkers = [
  'S04_BACKEND_CERT_PEM',
  'S04_DEV_BOOTSTRAP_SECRET',
  'S02_TEST_AUTH_',
  '/__development/session',
  'workspace_context',
  'check_optional_entitlement',
  'Open validation workspace',
  'Development workspace',
  'start_intelligence_turn',
  'cancel_intelligence_turn',
  'intelligence://event',
  'intelligence://failure',
];

function collectFrontendFiles(directory) {
  if (!existsSync(directory)) throw new Error('The frontend production output is missing.');
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = resolve(directory, entry.name);
    if (entry.isDirectory()) return collectFrontendFiles(path);
    return /\.(?:html|js|css)$/i.test(entry.name) ? [path] : [];
  });
}

const artifacts = collectFrontendFiles(frontendRoot);
if (artifacts.length === 0) throw new Error('No frontend production artifacts were found.');

if (includeNative) {
  const nativeArtifact = resolve(desktopRoot, 'src-tauri', 'target', 'release', 'foundation-desktop.exe');
  if (!existsSync(nativeArtifact) || !statSync(nativeArtifact).isFile()) {
    throw new Error('The Windows release executable is missing.');
  }
  artifacts.push(nativeArtifact);
}

for (const artifact of artifacts) {
  const contents = readFileSync(artifact);
  const marker = forbiddenMarkers.find((value) => contents.includes(Buffer.from(value)));
  if (marker) {
    throw new Error(`Development-only marker ${marker} was found in ${artifact}.`);
  }
}

console.log(`Production artifact exclusion passed for ${artifacts.length} artifact(s).`);
