// « Ma bibliothèque » : ce que le créateur a choisi dans Explorer.
//
// La sélection vit sur le disque, pas dans le navigateur : c'est le monteur IA
// qui doit la lire. Deux fichiers dans ma-bibliotheque/ :
//   selection.json  la donnée (id + date + note), écrite par le dashboard
//   SELECTION.md    la vue lisible par les agents, régénérée à chaque écriture
//
// Une entrée ne stocke que l'id de la référence. Le prompt, la démo et les
// catégories restent dans motion-library/ : une seule source, jamais de copie.

import fs from 'node:fs';
import path from 'node:path';

export function selectionPaths(root) {
  const dir = path.join(root, 'ma-bibliotheque');
  return { dir, json: path.join(dir, 'selection.json'), md: path.join(dir, 'SELECTION.md') };
}

function readLibrary(root) {
  try {
    return JSON.parse(fs.readFileSync(path.join(root, 'motion-library', 'library.json'), 'utf8'));
  } catch {
    return { entries: [], categories: {} };
  }
}

export function readSelection(root) {
  const { json } = selectionPaths(root);
  try {
    const s = JSON.parse(fs.readFileSync(json, 'utf8'));
    return { items: Array.isArray(s.items) ? s.items : [] };
  } catch {
    return { items: [] };
  }
}

/**
 * Ajoute, retire ou annote une référence. Refuse un id absent de la base :
 * le dashboard n'envoie que des ids qu'il a lus, tout le reste est une erreur.
 */
/** Réécrit SELECTION.md depuis la sélection et la base actuelles (après un import). */
export function refreshSelection(root) {
  save(root, readSelection(root), readLibrary(root));
}

export function writeSelection(root, { id, selected, note }) {
  if (typeof id !== 'string' || !id || id.length > 200) throw new Error('id invalide');
  const lib = readLibrary(root);
  const entry = lib.entries.find((e) => e.id === id);
  if (!entry) throw new Error(`référence inconnue : ${id}`);
  const sel = readSelection(root);
  const i = sel.items.findIndex((x) => x.id === id);
  if (selected === false) {
    if (i !== -1) sel.items.splice(i, 1);
  } else {
    const cur = i === -1 ? { id, added: new Date().toISOString(), note: '' } : sel.items[i];
    if (typeof note === 'string') cur.note = note.slice(0, 2000);
    if (i === -1) sel.items.unshift(cur);
  }
  save(root, sel, lib);
  return sel;
}

function save(root, sel, lib) {
  const { dir, json, md } = selectionPaths(root);
  fs.mkdirSync(dir, { recursive: true });
  const tmp = json + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify({ updated: new Date().toISOString(), items: sel.items }, null, 2));
  fs.renameSync(tmp, json);
  fs.writeFileSync(md, selectionMarkdown(sel, lib));
}

function selectionMarkdown(sel, lib) {
  const byId = new Map(lib.entries.map((e) => [e.id, e]));
  const cats = lib.categories || {};
  const lines = [
    '# Ma bibliothèque — les références choisies au tournage',
    '',
    'Généré par le dashboard (Explorer → « Ajouter à ma bibliothèque »). Ne pas éditer à la main.',
    '',
    'À lire **avant** `motion-library/INDEX.md` : ce sont les références que le créateur a',
    'retenues, avec sa note quand il en a laissé une. La note prime sur tout le reste.',
    'La charte graphique, elle, est `style-library/10-maison/` — elle habille toujours',
    'le résultat ; ces références donnent la mécanique (mouvement, rythme, transitions).',
    '',
  ];
  if (!sel.items.length) lines.push('_Aucune référence choisie pour l’instant._', '');
  for (const it of sel.items) {
    const e = byId.get(it.id);
    if (!e) {
      lines.push(`- ~~${it.id}~~ — n’existe plus dans la base (source retirée ou renommée)`);
      continue;
    }
    const file = `motion-library/prompts/${e.source}/${e.id}.md`;
    lines.push(`## ${e.titleFr || e.title}`, '');
    if (e.resume) lines.push(`${e.resume}`, '');
    lines.push(`- **Fiche** : \`${file}\``);
    if (e.styleId) lines.push(`- **Style** : \`${e.alias}/\` (DESIGN.md + cartes prêtes à l’emploi)`);
    else if (e.demo) lines.push(`- **Démo** : ${e.demoLocal || e.demo}`);
    lines.push(`- **Catégories** : ${e.categories.map((c) => cats[c]?.label || c).join(', ') || '—'} · ${e.format} · ${e.tech}`);
    if (e.mecanique) {
      lines.push(`- **Transitions** : ${e.mecanique.transitions}`);
      lines.push(`- **Rythme** : ${e.mecanique.rythme}`);
      lines.push(`- **Texte** : ${e.mecanique.texte}`);
      lines.push(`- **Techniques** : ${e.mecanique.techniques.join(', ')}`);
    }
    lines.push(`- **Ajouté le** : ${it.added.slice(0, 10)}`);
    if (it.note) lines.push('', `> ${it.note.replace(/\n/g, '\n> ')}`);
    lines.push('');
  }
  return lines.join('\n');
}
