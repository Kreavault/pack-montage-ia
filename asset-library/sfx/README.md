# SFX — la banque unique du montage

Seule banque de sons du dépôt. Elle contient 13 sons **fabriqués par synthèse** par
`python scripts/make-sfx.py` (sinus, bruit, filtres) : aucun enregistrement, aucun son venu
d'une banque ou d'une vidéo. Ils font partie du pack et tu peux les utiliser dans toutes tes
vidéos sans rien demander à personne.

Tu peux y ajouter les tiens : dépose le fichier ici, lance `python scripts/measure-sfx.py` et
ajoute une ligne au tableau. N'ajoute que des sons que tu as le droit d'utiliser (créés par
toi, ou sous une licence qui le permet).

**Les noms de fichiers sont des rôles** : pour changer un son, remplacer le fichier
en gardant son nom, puis **remesurer** (`python scripts/measure-sfx.py`) et reporter
le volume ici — un autre fichier n'a pas le même niveau.

## Les 13 sons

Mesures : `python scripts/measure-sfx.py` (FFmpeg astats et ebur128). Crête et RMS
sur tout le fichier, en dBFS ; M max = sonie momentanée maximale (fenêtre 400 ms,
LUFS). Zone active = du premier au dernier instant à moins de 30 dB du pic : c'est
là que tombe le son, le reste se coupe avec `data-media-start` / `data-duration`.

**Volume conseillé** (`data-volume`) = gain qui place le M max du son **15 dB sous
une voix à -19 LUFS** (règle du moteur). C'est un maximum.

| Fichier | Rôle | Se déclenche sur | Durée | Zone active | Crête dBFS | RMS dBFS | M max LUFS | Volume |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `whoosh.wav` | balayage court, grave | glare sweep, sortie hors champ, transition whip, ouverture du split | 0,62 s | 0,06–0,56 s | -3,0 | -18,3 | -15,5 | 0.12 |
| `whoosh-2.wav` | balayage court, plus clair | alterner avec `whoosh.wav` quand deux balayages se suivent | 0,60 s | 0,04–0,54 s | -3,0 | -19,7 | -15,4 | 0.12 |
| `pop.wav` | pop | apparition d'une carte, pill, badge, logo (`back.out`) | 0,34 s | 0–0,16 s | -3,0 | -18,3 | -16,2 (en boucle) | 0.13 |
| `click.wav` | clic | clic d'envoi, sélection, flip discret | 0,12 s | 0–0,02 s | -6,0 | -31,7 | -28,1 (en boucle) | 0.50 — **à valider à l'oreille** |
| `typing.wav` | frappe clavier | typewriter (caler `data-duration` sur la durée de frappe) | 6,40 s | 0,12–6,16 s | -6,0 | -30,4 | -25,4 | 0.37 — **à valider à l'oreille** |
| `shutter.wav` | déclencheur photo | punch-in en jump cut, freeze frame | 0,45 s | 0,03–0,21 s | -3,0 | -25,7 | -23,1 | 0.28 — **à valider à l'oreille** |
| `ding.wav` | ding clair | validation, case cochée, bonne réponse | 0,87 s | 0–0,72 s | -3,0 | -16,8 | -11,2 | 0.07 |
| `ding-synth.wav` | ding à deux notes | variante plus « tech » de `ding.wav` (interface, notification d'app) | 0,72 s | 0–0,67 s | -3,0 | -16,6 | -13,3 | 0.09 |
| `cash.wav` | caisse enregistreuse | chiffre ou compteur qui tombe, livrable révélé, victoire | 1,65 s | 0–1,32 s | -3,0 | -20,7 | -12,3 | 0.08 |
| `impact.wav` | impact grave | mot-clé massif qui claque (CTA), slam du hook | 2,50 s | 0–1,59 s | -2,0 | -20,1 | -15,4 | 0.12 |
| `riser.wav` | montée | montée vers un moment fort : le son grossit pendant 3,6 s et s'arrête net à son sommet, le démarrer 3,6 s avant l'impact | 3,60 s | 0,74–3,59 s | -3,0 | -21,9 | -13,0 | 0.09 |
| `buzzer.wav` | buzzer d'erreur | rejet, erreur, « ni X ni Y » | 0,80 s | 0–0,79 s | -3,0 | -9,4 | -9,7 | 0.06 |
| `horloge.wav` | tic-tac | attente, compte à rebours, tension (10 s pile, se boucle sans à-coup) | 10,00 s | 0,01–9,81 s | -6,0 | -30,7 | -27,6 | 0.48 — **à valider à l'oreille** |

Mesuré le 2026-11-28. `click.wav` et `pop.wav` durent moins que la fenêtre de 400 ms : leur
sonie est mesurée joués en boucle (le son, pas le silence autour). Les sons faits de clics
(`click`, `typing`, `shutter`, `horloge`) pèsent peu en sonie pour une crête élevée, d'où un
volume conseillé haut : ces quatre volumes sont **à valider à l'oreille** sur un vrai montage,
et on descend dès qu'un clic passe devant la voix.

Les sons sont en mono, 44,1 kHz, 16 bits. Pour en modifier un : changer sa recette dans
`scripts/make-sfx.py`, relancer `python scripts/make-sfx.py <nom>`, puis remesurer.

## Règles

- Clips `<audio>` : `data-start` = timestamp de l'animation soulignée,
  `data-duration` (et `data-media-start` si la zone active ne commence pas à 0) pour
  ne garder que le son utile, `data-track-index` dédié (≥ 10).
- La voix reste à 1.0. Un SFX ne dépasse jamais le volume conseillé ci-dessus
  (15 dB sous la voix) ; on descend s'il se répète.
- Un son par élément ; pas de son sur les micro-éléments répétés (cases d'une grille,
  lettres) ni sur les swaps de sous-titres.
- Pas plus de 2 SFX simultanés.
- Au-delà d'une dizaine d'éléments `<audio>` dans une composition, pré-mixer les SFX
  en un seul fichier (ffmpeg `adelay` + `amix`) : au-delà, une piste a été rejouée à
  t=0 au rendu (constaté par le pack).
