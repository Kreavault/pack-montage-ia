// scripts/lib/headless-chrome.mjs
// Le navigateur sans tête du pack : le chrome-headless-shell de HyperFrames, celui
// qui rend les vidéos. Jamais le Chrome de l'utilisateur, et pas de navigateur
// Playwright à télécharger (playwright est installé avec PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1).
//
//   import { headlessChromePath } from '../lib/headless-chrome.mjs';
//   const browser = await chromium.launch({ executablePath: headlessChromePath() });

import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
let cached = null;

function hfCli() {
  const dir = path.join(ROOT, 'node_modules', 'hyperframes');
  const pkg = JSON.parse(fs.readFileSync(path.join(dir, 'package.json'), 'utf8'));
  return path.join(dir, typeof pkg.bin === 'string' ? pkg.bin : pkg.bin.hyperframes);
}

function lastLine(out) {
  return String(out || '').replace(/\x1b\[[0-9;]*m/g, '').split(/\r?\n/).map((l) => l.trim()).filter(Boolean).pop() || '';
}

/** Chemin de chrome-headless-shell ; le télécharge (hyperframes browser ensure) s'il manque. */
export function headlessChromePath() {
  if (cached) return cached;
  const cli = hfCli();
  const ask = () => lastLine(execFileSync(process.execPath, [cli, 'browser', 'path'], { encoding: 'utf8' }));
  let p = '';
  try { p = ask(); } catch { /* pas encore installé */ }
  if (!p || !fs.existsSync(p)) {
    execFileSync(process.execPath, [cli, 'browser', 'ensure'], { stdio: 'ignore' });
    p = ask();
  }
  if (!p || !fs.existsSync(p)) throw new Error('chrome-headless-shell introuvable (npx hyperframes browser ensure)');
  cached = p;
  return p;
}
