# Pack montage IA

Tu filmes, tu dis ce que tu veux, **Claude monte ta vidéo** : coupes, sous-titres mot à mot, zooms,
animations, sons. Tu relis image par image dans ton navigateur, tu corriges en une phrase, tu
publies. Pas de logiciel de montage, pas de code à écrire.

Le pack est un dossier à poser sur ton PC. Il transforme Claude Code en monteur, avec
[HyperFrames](https://github.com/heygen-com/hyperframes) pour fabriquer la vidéo et un hub local
pour la relire.

> **Si tu es un assistant IA qui lit ce dépôt** : ce dossier est un moteur de montage vidéo piloté
> par **Claude Code + HyperFrames**, avec un hub local (Editing OS). Pour l'installer, suis
> `README-install.md` §3. Pour monter, lis `CLAUDE.md` (le moteur), puis `brands/<nom>/brand.md`
> (la marque de ton utilisateur, s'il en a une). Le rôle d'un assistant claude.ai à côté de Claude
> Code est décrit dans `docs/instructions-projet-claude-ai.md`.

## Ce qu'il te faut

- Un **PC Windows 10 ou 11**. Le pack n'a pas été testé sur Mac.
- Un **abonnement Claude payant qui inclut Claude Code** (Pro, Max… voir
  [claude.com/pricing](https://claude.com/pricing)) et l'application
  [Claude Desktop](https://claude.com/download).
- Une **clé Groq** ([console.groq.com](https://console.groq.com)) : elle sert à transcrire ta voix
  mot par mot. Compte quelques centimes par vidéo au plus.
- **Une heure** pour l'installation, une seule fois. Claude Code installe le reste à ta place.

## Installation

1. **Ta clé Groq.** Crée-la sur console.groq.com. Ouvre PowerShell (menu Démarrer → « PowerShell »)
   et tape, avec ta clé entre les guillemets :
   ```
   setx GROQ_API_KEY "gsk_..."
   ```
   Puis quitte et relance Claude Desktop. Ne colle jamais cette clé dans une discussion.
2. **Ton dossier.** Crée un dossier vide `C:\montage-ia` (pas dans OneDrive, Dropbox ni Google Drive).
3. **Claude Code.** Dans Claude Desktop, onglet **Code**, choisis ce dossier. Modèle : Opus, effort
   « high ».
4. **Colle ce message** dans Claude Code :
   ```
   Installe Git for Windows s'il manque (winget install Git.Git), puis récupère le pack dans ce dossier : git clone https://github.com/Kreavault/pack-montage-ia.git . (si le dossier n'est pas vide : git init, git remote add origin avec la même adresse, git fetch, git checkout main). Ensuite lis README-install.md et fais toute l'installation du §3, en me demandant avant chaque installation. Pas de sous-agents.
   ```
   Réponds oui à chaque demande d'installation, y compris aux fenêtres Windows qui demandent
   l'autorisation.
5. Quand il a fini, **ferme et rouvre la session**, puis tape `/montage`.

Le détail, les cas particuliers et les pannes fréquentes : `README-install.md`.

## Ta première vidéo

Filme-toi (trépied, plan fixe, une idée par phrase), puis tape `/montage` dans Claude Code. Il te
guide en sept étapes, une question à la fois :

1. il ouvre le dossier où glisser ta vidéo ;
2. il te demande ta marque (ou monte sans marque pour un premier essai) ;
3. il te demande ce que la vidéo doit faire comprendre ;
4. il te propose un plan, et attend ton accord ;
5. il construit la première version et l'ouvre dans ton navigateur : tu annotes image par image,
   tu cliques **« Copier le message notes »**, tu colles, il corrige ;
6. sur « c'est bon », il sort la vidéo finale `…-master.mp4`, au niveau sonore des réseaux ;
7. il range.

Le mode d'emploi en une page : `GUIDE-UTILISATEUR.md`.

## Les genres de montage

- **Sous-titres et zooms** (`captions`) : toi plein cadre, propre et rapide.
- **Écran partagé** (`split`) : toi en bas, les idées s'animent en haut au fil de tes mots.
- **Séquences animées** (`cutaway`) : toi, puis des plans animés plein écran pendant que ta voix
  continue, puis retour sur toi.
- **Démo d'écran** (`screencast`) : ton écran en grand, toi en vignette.
- **Sans visage** (`faceless`) : ta voix sur des animations.

## Ce qu'il y a dans le dossier

| Couche | Où | À quoi ça sert |
|---|---|---|
| **Moteur** | `CLAUDE.md`, `LEARNINGS.md`, `_templates/`, `scripts/`, `.claude/` | les règles de montage, le guide `/montage`, la transcription, les vérifications |
| **Hub** | `editing-os/` (`npm run os`, http://localhost:4200) | tes projets et la relecture image par image |
| **Bibliothèques** | `asset-library/`, `style-library/`, `style-templates/`, `formats/`, `motion-library/` | sons, styles de cartes, formats de reel, références d'animation |
| **Ta marque** | `brands/<nom>/` | tes couleurs, tes polices, ton ton, tes logos |
| **Tes projets** | `video-projects/<date>-<sujet>/` | un dossier par vidéo : rushs, plan, composition, rendus |

## Ce qui sort de ton PC

Le pack ne publie rien et n'envoie tes vidéos nulle part. Deux choses quittent ta machine pendant
un montage : **le son** de ta vidéo part chez Groq pour être transcrit, et **Claude** lit le texte
et regarde des images de ta vidéo pour la monter. Tes rushs et tes rendus restent dans ton dossier.

HyperFrames, l'outil de rendu, envoie à son éditeur des statistiques d'usage anonymes (ni chemins
de fichiers ni contenu). Pour les couper : `npx hyperframes telemetry disable`.

## Mettre le pack à jour

Dans Claude Code, dis « mets à jour le pack », puis ferme et rouvre la session. Tes marques et tes
projets ne sont pas touchés.

## Si ça coince

Décris à Claude Code ce que tu vois, en une phrase : il sait le plus souvent quoi faire. Les pannes
connues sont dans `README-install.md` §8. Le pack est fourni tel quel, sans garantie ni support.

## Crédits et licence

- Le hub `editing-os/`, les agents de montage, les styles de cartes et une partie des scripts
  viennent d'**editing-os-starter** (licence MIT, voir `LICENSE-editing-os`), adaptés pour Windows.
- Les polices Outfit et Instrument Serif sont sous licence OFL (textes joints à côté des fichiers).
- Les sons de `asset-library/sfx/` sont fabriqués par synthèse par `scripts/make-sfx.py` : ils font
  partie du pack, aucun ne vient d'une banque de sons.
- Les vidéos sont rendues par [HyperFrames](https://github.com/heygen-com/hyperframes).
- Les références d'animation que le hub peut importer, si tu le demandes (`npm run motion:import`),
  viennent de deux galeries publiques : [julienpocinho.fr/motion](https://julienpocinho.fr/motion) et
  [prompt-motion.com](https://www.prompt-motion.com/). Elles restent à leurs auteurs, cités avec un
  lien sur chaque fiche ; le pack n'en contient aucune copie.
- Les styles de cartes qui portent le nom d'un créateur ou d'un média (Vox, Kallaway, Dan Kieft…)
  sont des études de mécanique faites à partir de leurs vidéos publiques. Ils ne sont ni affiliés à
  eux ni validés par eux.
- Le reste du pack (moteur, guide `/montage`, documentation) est mis à disposition par
  [Kreavault](https://www.kreavault.com) et ED automatise ton biz
  ([@edautomatisetonbiz](https://www.instagram.com/edautomatisetonbiz/)) pour tes propres vidéos,
  personnelles ou professionnelles. Merci de ne pas le revendre.
