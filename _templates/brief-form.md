# Messages typés — ce que le chat envoie à Claude Code

Un message = une étape. Copier le gabarit, remplir, coller dans Claude Code. Les champs entre
`< >` sont à remplir ; les valeurs séparées par `|` sont les seules admises ; les champs marqués
**libre** sont du texte normal — c'est là que se décide la vidéo, ne pas les réduire à des mots-clés.
Chaque message se termine par « Pas de sous-agents. »

---

## 1. `brief` — lance l'intake et le beat sheet

```
Étape : brief
Projet : video-projects\<AAAA-MM-JJ>-<slug>
Marque : <nom>
Rushs :
  - <fichier ou chemin> → A-roll | B-roll | audio | écran
  - (un par ligne ; « réutilise le rough cut et la transcription de <projet> » est accepté)
Plateforme et format : IG Reels 9:16 | TikTok 9:16 | YouTube Shorts 9:16 | YouTube 16:9 | LinkedIn 1:1 | autre : <préciser>
Mode : captions | split | cutaway | screencast | faceless
Durée cible : <secondes>
Message et structure : <libre — ce que la vidéo doit faire comprendre, dans l'ordre>
Séquences motion design : <libre — par moment, ce qui doit apparaître> | propose
Ingrédients : <parmi : lower third, logo, B-roll, musique, CTA, titre d'ouverture, chapitres, fond vert, fond remplacé, grille, checklist, chiffres animés>
Contraintes : <libre — interdits, noms à orthographier, choses à garder telles quelles, limites de temps ou de crédits>

Fais l'intake, propose le beat sheet, attends mon OK. Pas de sous-agents.
```

Un brief incomplet n'est pas un problème : l'intake comble ce qu'il peut, Claude Code pose le
reste en une seule fois (5 questions maximum).

---

## 2. `ok-beat-sheet` — valide le plan et lance la construction

```
Étape : ok-beat-sheet
Ajustements :
  - <une ligne par ajustement, en désignant la ligne du beat sheet concernée> | aucun
Écarts validés : <ceux que le beat sheet listait> | tous | aucun

Construis la v1 : rough cut puis effets. Snapshots à chaque effet, rendu draft vérifié (autoverify + verif-montage), corrige, puis ouvre la relecture dans le hub. Pas de rendu final. Pas de sous-agents.
```

---

## 3. `notes` — corrections après relecture

Produit par le hub : dans la relecture (`http://localhost:4200/#/review/<slug>`), l'humain pose
ses retours image par image puis clique **« Copier le message notes »** ; le message ci-dessous
arrive tout prêt dans le presse-papiers. On peut aussi l'écrire à la main.

```
Étape : notes
Version : v<N> → v<N+1>
<mm:ss> (f<image>) <une note : ce qu'on voit, ce qu'on veut à la place>
<mm:ss> (f<image>) <une note>
(une note par ligne, toujours avec le timecode — le numéro d'image, à 30 i/s, est ajouté par le hub ;
à la main, le timecode seul suffit ; « global : … » pour une règle qui vaut partout)

Archive la v<N>, corrige exactement ces points et rien d'autre, snapshots sur chaque point corrigé, puis rendu draft v<N+1> vérifié (autoverify + verif-montage) et relecture dans le hub. Pas de sous-agents.
```

---

## 4. `render` — rendu final

```
Étape : render
Version : v<N>
Export : draft | master
(draft = renders\<slug>-vN.mp4, voix -19 LUFS, fichier de contrôle ; master = rendu qualité publication puis master.py → renders\<slug>-vN-master.mp4, -14 LUFS, true peak -1 dBTP, prêt à poster)

Rends le MP4 dans renders\, vérifie-le (autoverify + verif-montage, PASS obligatoires) et regarde 3 images du fichier final, donne la durée du rendu et les caractéristiques du fichier. Pas de sous-agents.
```

---

## 5. `close` — clôture du projet (optionnel)

```
Étape : close
Template : non | oui : <nom du template, ce qu'il doit paramétrer>
Learnings : <ce qu'on a appris et qu'on veut garder> | rien

Mets à jour BEAT_SHEET.md avec les timecodes finaux, ajoute les learnings à LEARNINGS.md, crée le template seulement si demandé. Commite en local brief.md, BEAT_SHEET.md, assets\transcript.json, la composition (index.html, compositions\, meta.json, hyperframes.json, package.json) et les SFX ajoutés à asset-library\sfx\ — jamais les rushs, rendus, versions, musique, polices de projet ni node_modules. Pas de push (le dépôt du pack est en lecture seule). Arrête les serveurs encore ouverts (previews, hub, Studios). Pas de sous-agents.
```

---

## Pourquoi cette forme

- Les listes fermées (mode, plateforme, rôle des rushs, ingrédients) empêchent une IA d'inventer
  une mise en page ou un format : une valeur inconnue déclenche une question, pas une improvisation.
- Les champs libres gardent la créativité là où elle doit être : le message, les séquences, les
  contraintes.
- Le vrai garde-fou n'est pas le formulaire, c'est le OK sur le beat sheet avant de construire.
- Ces messages sont aussi le protocole interne du guide `/montage` : il les construit à partir des
  réponses de l'humain, qui ne les voit pas (sauf le `brief` venu de son assistant claude.ai).
