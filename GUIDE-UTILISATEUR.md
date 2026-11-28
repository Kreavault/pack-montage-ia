# Monter une vidéo — mode d'emploi en une page

Tu n'as rien à savoir de technique. Tu filmes, tu dis ce que tu veux, Claude Code monte,
tu relis, tu publies.

## Une seule fois : l'installation

Il te faut : un PC Windows, un abonnement Claude payant qui inclut Claude Code, et une clé Groq
(console.groq.com, quelques centimes par vidéo au plus). Suis `README-install.md` §2 : quatre
gestes de ta part, et Claude Code installe le reste. Compte une heure.

Facultatif : un assistant claude.ai pour ta marque, qui prépare tes briefs et écrit tes
descriptions (`docs/instructions-projet-claude-ai.md`). Tu peux très bien commencer sans.

## À chaque vidéo

**1. Filme.** Trépied, plan fixe, lumière sur le visage, 1 à 2 m du mur, pièce calme.
Une idée par phrase, petite pause après chaque idée. Si un effet doit apparaître à un
endroit (ta main, un objet), tiens la pose une seconde. 2 secondes de pièce vide à la fin.
Transfère le fichier d'origine (câble, Drive, AirDrop), jamais par WhatsApp.

**2. (Facultatif) Prépare le brief avec ton assistant claude.ai**, si tu en as un. Dis-lui par
exemple : « Nouveau reel : je veux expliquer que … ». Il te rend un bloc qui commence par
« Étape : brief ». Copie-le. Sinon, saute cette étape : Claude Code te posera les questions
lui-même.

**3. Ouvre Claude Code** (Claude Desktop → onglet Code → ton dossier de montage) et tape :

```
/montage
```

**4. Suis les étapes.** Il te dit tout : où glisser ta vidéo (il ouvre le dossier), quelle
marque, ce que la vidéo doit dire, le plan. Tu réponds en cliquant sur les cartes ou en
une phrase. Tu valides le plan avant qu'il construise.

**5. Relis.** Ta vidéo s'ouvre dans ton navigateur. Flèches ← → pour avancer image par
image, ↑ pour poser une remarque à l'endroit exact. Quand tu as fini, clique
**Copier le message notes** et colle-le dans Claude Code. Il corrige, tu relis à nouveau.
Quand ça te va : « c'est bon ».

**6. Publie.** Il te donne le fichier final (`…-master.mp4`), au bon niveau sonore pour
les réseaux, et ouvre le dossier où il se trouve. Si tu as un assistant claude.ai relié à ton
dossier, dis-lui juste que la vidéo est prête : il écrit la description et note ce qui a marché
dans le journal de ta marque.

## Mettre le pack à jour

De temps en temps, en début de session : dans Claude Code, dis « mets à jour le pack » (il
sauvegarde tes fichiers, récupère la nouvelle version et réinstalle ce qui a changé), puis ferme
et rouvre la session. Tes marques et tes projets ne sont pas touchés.

## Qui fait quoi

| | Claude Code (`/montage`) | Ton assistant claude.ai (facultatif) |
|---|---|---|
| Connaît | les règles de montage, ta vidéo image par image, ta marque | ta marque, ton ton, ton audience |
| Avant | les questions sur ce que la vidéo doit dire | le brief : quoi dire, à qui, dans quel ordre |
| Pendant | le montage, les animations, les corrections | un avis sur le plan, si tu lui colles |
| Après | le fichier final | la description, la publication |
| Garde en mémoire | les règles de montage et ce qu'il apprend d'une vidéo à l'autre | ta marque et le journal de tes vidéos (s'il est relié à ton dossier) |

## Phrases utiles dans Claude Code

- « où en est-on ? » — il te dit l'étape et la prochaine action.
- « recommence l'étape » — il reprend l'étape en cours.
- « arrête tout » — il s'arrête proprement et sauvegarde.
- « explique » — il redit la même chose avec le pourquoi.

## Si ça coince

- Claude Code parle de sous-agents ou de « workflow » : dis « pas de sous-agents, réponds
  directement ».
- Un nom est mal écrit dans les sous-titres : dis-le lui, il l'ajoute à ta marque pour les
  prochaines fois.
- La relecture ne s'ouvre pas : dis « ouvre la relecture », il relance le hub.
- « Copier le message notes » ne copie rien : clique « Télécharger .json » et dis à Claude Code
  où est le fichier.
- Le rendu est lent : ferme Chrome et les applis lourdes, c'est l'ordinateur qui calcule.
- Tu atteins la limite de ton abonnement Claude en plein montage : reprends plus tard avec
  `/montage`, puis **Reprendre**.
- Pour tout le reste : décris ce que tu vois, en une phrase. Il saura. La liste des pannes
  connues est dans `README-install.md` §8.
