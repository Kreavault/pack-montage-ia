// editing-os/lib/platform.mjs
// Ce qui change entre macOS et Windows, au même endroit.
//
// - Le CLI HyperFrames est lancé avec le node courant sur sa copie locale
//   (node_modules/hyperframes, version figée dans package.json), jamais par
//   npx : sous Windows npx est un .cmd, que Node refuse de lancer sans shell,
//   et un shell réinterpréterait les arguments.
// - Python s'appelle `python` sous Windows ; `python3` y est un raccourci du
//   Microsoft Store qui échoue.
// - Arrêter un rendu doit arrêter ses workers Chrome : sous Windows,
//   child.kill() ne touche que le process direct, taskkill /T prend l'arbre.

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

export const IS_WIN = process.platform === 'win32';
export const ROOT = path.resolve(import.meta.dirname, '..', '..');
export const PYTHON = IS_WIN ? 'python' : 'python3';

// Les scripts Python impriment ✓ ✗ → : sans UTF-8 forcé, une sortie redirigée
// (le hub lit par un tuyau) passe en cp1252 sous Windows et le script plante.
export const CHILD_ENV = { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' };

let cliPath = null;
export function hfCli() {
  if (cliPath) return cliPath;
  const dir = path.join(ROOT, 'node_modules', 'hyperframes');
  const pkg = JSON.parse(fs.readFileSync(path.join(dir, 'package.json'), 'utf8'));
  const bin = typeof pkg.bin === 'string' ? pkg.bin : pkg.bin.hyperframes;
  cliPath = path.join(dir, bin);
  return cliPath;
}

/** { cmd, args } d'un appel `hyperframes <args>` sans npx ni shell. */
export function hf(args) {
  return { cmd: process.execPath, args: [hfCli(), ...args] };
}

/** Arrête un process et tous ses descendants. */
export function killTree(child) {
  if (!child || child.exitCode !== null) return;
  if (IS_WIN && child.pid) {
    spawn('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore', windowsHide: true });
  } else {
    child.kill('SIGTERM');
  }
}

/** Montre un fichier dans l'explorateur du système. */
export function revealArgs(p) {
  // explorer.exe sort en code 1 même quand il a réussi : l'appelant ignore le code.
  if (IS_WIN) return { cmd: 'explorer.exe', args: [`/select,${p}`], ignoreExit: true };
  if (process.platform === 'darwin') return { cmd: 'open', args: ['-R', p], ignoreExit: false };
  return { cmd: 'xdg-open', args: [path.dirname(p)], ignoreExit: false };
}

/** Un slug de projet : minuscules, chiffres, tirets. Rien qui puisse sortir du dossier. */
export const SLUG_RE = /^[a-z0-9][a-z0-9-]{0,99}$/;
export const isSlug = (s) => typeof s === 'string' && SLUG_RE.test(s);
