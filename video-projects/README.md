# video-projects/

Un dossier par tournage, daté : `video-projects/AAAA-MM-JJ-sujet-en-kebab/`.
Le hub (`npm run os`, http://localhost:4200) les liste tous.

Chaque projet est autonome :

```
inbox/             rushs originaux déposés par l'humain — jamais modifiés (non versionné)
_work/             transcripts, frames, scripts, snapshots (non versionné, ignoré par le hub)
assets/            copie normalisée du rush (1080×1920, 30 fps, -g 15), sfx, logos, icônes
compositions/      sous-compositions HyperFrames
index.html         composition racine
hyperframes.json   configuration HyperFrames
meta.json          slug, title, format, mode, width, height, fps, brand, language (+ blocs render / verify)
brief.md           le brief
BEAT_SHEET.md      le plan validé, tenu à jour à chaque version
review/            retours horodatés du hub, un fichier par rendu
renders/           MP4 (non versionné) — <slug>-vN.mp4, publication en <slug>-vN-master.mp4
versions/          archives v1, v2, … (non versionné)
```

Toujours lancer la CLI HyperFrames depuis le dossier du projet : elle résout `assets/`,
`compositions/` et `renders/` depuis le dossier courant.

Nouveau projet à partir d'un format du pack : `/reel-format`, ou à la main
`cp -R style-templates/reel-0N-<format>/. video-projects/AAAA-MM-JJ-<sujet>/`.
