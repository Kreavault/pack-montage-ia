# Pack montage IA — installation, marque, première vidéo

Ce guide se suit seul : tu fais quatre gestes, Claude Code installe le reste. Il suppose
**Windows 10 ou 11**, la seule plateforme testée. Compte une heure, une seule fois.

## 0. Comment ça marche, en cinq phrases

- `CLAUDE.md` à la racine est le **moteur** : Claude Code le lit à chaque session et s'y tient.
  Il décrit comment monter, quoi décider seul et quoi te demander.
- `/montage` est le **guide pas à pas** : une étape à la fois, des cartes à cliquer, zéro jargon.
  C'est par là que tu commences (`GUIDE-UTILISATEUR.md`).
- `brands/<nom>/brand.md` est **ta marque** : couleurs, polices, personnes, orthographe, interdits.
  Le moteur ne connaît aucune marque ; c'est ce fichier qui rend le montage « à toi ».
- Le **hub** (http://localhost:4200) montre tes projets et sert à relire chaque version image par
  image ; tes retours partent vers Claude Code d'un clic.
- Tes rushs et tes rendus **restent dans ton dossier**. Seuls le son (pour la transcription, chez
  Groq) et ce que Claude lit pour monter quittent ta machine.

## 1. Ce qu'il te faut

- Un PC **Windows 10 ou 11**. Un portable récent suffit (repère : un i7 4 cœurs sans carte
  graphique, 16 Go, rend 30 s de vidéo en 4 minutes environ). Pas besoin de carte graphique.
- Un **abonnement Claude payant qui inclut Claude Code** (Pro, Max… voir claude.com/pricing) et
  l'application **Claude Desktop** (claude.com/download).
- Une **clé API Groq** (console.groq.com). Elle sert à transcrire ta voix mot par mot : quelques
  centimes par vidéo au plus, et les réponses sont gardées en cache.
- Un dossier **hors OneDrive / Dropbox / Google Drive** (ex. `C:\montage-ia`) : la synchronisation
  et le rendu vidéo ne font pas bon ménage.

Git, Node.js, FFmpeg, Python et le plugin HyperFrames sont installés par Claude Code (§2, étape 4).

## 2. Installation — ce que tu fais, toi

1. **La clé Groq.** Crée un compte sur console.groq.com, puis une clé. Ouvre PowerShell (menu
   Démarrer → « PowerShell ») et tape, avec ta clé entre les guillemets :
   ```
   setx GROQ_API_KEY "gsk_..."
   ```
   Puis **quitte et relance Claude Desktop** : une application déjà ouverte ne voit pas la
   nouvelle clé. **Ne colle jamais la clé dans une discussion.**
2. **Le dossier.** Crée un dossier vide `C:\montage-ia`.
3. **Claude Code.** Claude Desktop → onglet **Code** → choisis ce dossier. Modèle : Opus, effort
   « high » (le réglage avec lequel le pack a été mis au point).
4. **Colle ce message** dans Claude Code :
   ```
   Installe Git for Windows s'il manque (winget install Git.Git), puis récupère le pack dans ce dossier : git clone https://github.com/Kreavault/pack-montage-ia.git . (si le dossier n'est pas vide : git init, git remote add origin avec la même adresse, git fetch, git checkout main). Ensuite lis README-install.md et fais toute l'installation du §3, en me demandant avant chaque installation. Pas de sous-agents.
   ```
   Réponds oui à chaque demande, y compris aux fenêtres Windows qui demandent l'autorisation.
   S'il dit qu'une commande est « introuvable » juste après l'avoir installée : ferme la session,
   rouvre-la, et dis « continue l'installation ».
5. **À la fin**, il te donne la liste de ce qu'il a installé. **Ferme et rouvre la session**, puis
   tape `/montage`.

## 3. Installation — la procédure que suit Claude Code

Cette partie s'adresse à Claude Code. Règles : tu demandes avant chaque installation, tu
travailles seul (pas de sous-agents), tu n'affiches jamais la clé Groq, et tu n'installes rien
d'autre que ce qui suit (pas de Whisper local, pas de synthèse vocale ni de musique locale, pas
de Docker).

1. **Outils manquants**, un par un, seulement s'ils manquent :
   - Node.js LTS : `winget install OpenJS.NodeJS.LTS`
   - FFmpeg : `winget install Gyan.FFmpeg`
   - Python 3.13 : `winget install Python.Python.3.13`, puis `python -m pip install requests`
     (sous Windows la commande est `python` ; `python3` ouvre le Microsoft Store)
   - le CLI `claude` s'il n'est pas reconnu : `irm https://claude.ai/install.ps1 | iex`
   - le plugin HyperFrames : `claude plugin marketplace add heygen-com/hyperframes` puis
     `claude plugin install hyperframes@hyperframes`

   Après une installation par winget, la session en cours ne voit pas toujours la nouvelle
   commande : recharge le PATH dans la commande suivante, ou demande à l'humain de fermer et
   rouvrir la session puis de dire « continue l'installation ». Si `winget` est introuvable,
   propose d'ajouter `%LOCALAPPDATA%\Microsoft\WindowsApps` au PATH utilisateur ; si `claude`
   reste introuvable après son installation, propose d'y ajouter `%USERPROFILE%\.local\bin`.
2. **Dépendances du pack**, à la racine du dossier, en PowerShell :
   `$env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1'; npm install`, puis `git restore package-lock.json`
   (npm le réécrit selon sa version ; il doit rester celui du dépôt). Un avertissement sur le
   script d'installation d'esbuild s'ignore.
3. **Navigateur de rendu et contrôle** : `npx hyperframes browser ensure`, puis
   `npx hyperframes doctor`. Toutes les lignes requises doivent être OK. Les éléments optionnels
   (whisper-cpp, Kokoro, MusicGen, Docker) s'ignorent, comme un éventuel message sur des fichiers
   Git LFS du plugin.
4. **Version du plugin** : `claude plugin list` doit donner pour hyperframes la même version que
   `package.json`. Si elles diffèrent, dis-le. N'active pas la mise à jour automatique du plugin :
   sa version doit rester celle que fige `package.json`.
5. **Clé Groq** : vérifie que `GROQ_API_KEY` est lue (donne sa longueur, jamais sa valeur). Si
   elle manque : l'humain refait l'étape 1 du §2, quitte et relance Claude Desktop.
6. **Runtime Visual C++ 2015-2022 x64** : vérifie qu'il est présent et récent. Sinon, donne le
   lien de l'installeur officiel (https://aka.ms/vs/17/release/vc_redist.x64.exe, droits
   administrateur) : sans lui, le détourage plante avec « DLL initialization routine failed ».
7. **Sauvegarde locale** : dans ce dépôt seulement (sans `--global`),
   `git config user.name "Monteur"`, `git config user.email "monteur@local"` et
   `git config pull.rebase false`. Le dépôt du pack est en lecture seule : on y commite en local
   pour garder l'historique des montages, on ne pousse jamais.
8. **Hub** : lance `npm run os` en tâche de fond, vérifie que http://127.0.0.1:4200 répond (en
   PowerShell, teste `127.0.0.1` et non `localhost`), puis arrête-le.
9. **Compte rendu** : la liste des versions installées, la sortie de `doctor`, ce qui reste
   éventuellement à faire par l'humain, puis : « Ferme et rouvre la session, puis tape /montage. »

Les commandes du pipeline (`npm run`, `npx hyperframes`, `node scripts\…`, `python scripts\…`,
`ffmpeg`, `git`…) sont autorisées d'avance par `.claude\settings.json` : pas de demande de
permission à chaque étape d'un montage.

## 4. Créer ta marque

Une marque = un compte ou un projet avec sa propre identité. Dix minutes, une seule fois, et tu
peux t'en passer pour un premier essai (le montage prend alors le style par défaut `10-maison`).

Le plus simple : à l'étape 2 de `/montage`, choisis **Créer ma marque**. Cinq questions, et le
fichier est écrit.

Pour partir de ton site, colle dans Claude Code :

```
Crée brands\<nom>\brand.md à partir du gabarit brands\_template\brand.md. Sources : mon site <URL> (couleurs, polices, ton), les logos que je dépose dans brands\<nom>\assets\, et ces infos : <qui parle dans les vidéos et comment l'afficher, plateformes visées, durée habituelle, ce qu'on ne fait jamais>. Pour les couleurs, donne les codes hex exacts lus sur le site. Montre-moi le fichier et attends mon OK avant d'écrire. Pas de sous-agents.
```

À relire surtout : l'orthographe des noms propres (la ligne « Noms propres à orthographier » part
à la transcription, pour que les sous-titres écrivent juste le nom de ta marque), les personnes et
ce qu'on affiche sous leur nom, la palette.

Logos : en PNG sur fond transparent dans `brands\<nom>\assets\` (le logo complet et, si possible,
l'icône seule). Polices : des `.woff2` **sous licence libre** (OFL, par exemple Google Fonts) dans
`brands\<nom>\assets\fonts\`. Des captures de montages que tu aimes : `brands\<nom>\assets\refs\`.

Pour un style de cartes à tes couleurs, demande à Claude Code de copier `style-library\10-maison`
en `style-library\<NN>-<nom>` avec un `tokens.css` aux couleurs et polices de ton `brand.md`, puis
d'ajouter la ligne « Style : style-library\<NN>-<nom> » dans `brand.md`.

## 5. Ta première vidéo

1. **Filme.** Trépied, plan fixe, lumière sur le visage, 1 à 2 m du mur, pièce calme, **une idée
   par phrase**, petite pause après chaque idée, geste tenu une seconde là où un effet doit
   apparaître, 2 secondes de pièce vide à la fin. Vise 45 à 55 s de prise pour 35 à 45 s montées.
2. **Transfère le fichier d'origine** (câble, Drive, AirDrop). Jamais par WhatsApp ou Messenger,
   qui compressent l'image.
3. Dans Claude Code, tape `/montage` et suis les étapes : il crée le dossier du projet, ouvre
   celui où glisser ta vidéo, te demande la marque et ce que la vidéo doit dire, propose le plan,
   construit, ouvre la relecture.
4. **Relis** dans ton navigateur : flèches ← → image par image, ↑ pour une remarque, puis
   **« Copier le message notes »** et colle dans Claude Code.
5. « c'est bon » → la vidéo finale `renders\…-master.mp4`. C'est celle-là que tu publies.

Une musique libre de droits (par exemple pixabay.com/music) se dépose dans `asset-library\music\`
si le montage en veut une. Pour changer le fond derrière toi : fond vert tendu et bien éclairé,
toi à 1,5-2 m du fond.

Un montage complet demande pas mal de travail à Claude. Si tu atteins la limite de ton abonnement
en cours de route, reprends plus tard : `/montage`, puis **Reprendre**.

## 6. Un assistant claude.ai pour ta marque (facultatif)

Un projet claude.ai peut préparer tes briefs, relire les plans et écrire tes descriptions, dans
le ton de ta marque. Les instructions à lui coller sont dans
`docs\instructions-projet-claude-ai.md`, en deux versions : projet relié à ton dossier de montage
(recommandé), ou projet sans lien.

## 7. Mettre le pack à jour

Dans Claude Code, en début de session : « mets à jour le pack ». Il sauvegarde tes fichiers en
local, récupère la nouvelle version, réinstalle ce qui a changé, puis te demande de fermer et
rouvrir la session. Tes marques et tes projets ne sont pas touchés.

Si tu modifies toi-même un fichier du moteur (`CLAUDE.md`, `scripts\`, `.claude\`, `editing-os\`),
une mise à jour peut entrer en conflit avec ta modification : Claude Code s'arrête alors et te dit
quel fichier est en cause, sans rien perdre. Pour adapter une règle à ta marque, écris-la plutôt
dans ton `brand.md` : il passe avant le moteur.

## 8. Problèmes fréquents

- **Claude Code lance des sous-agents ou un « workflow »** : arrête-le (bouton stop) et réponds
  « pas de sous-agents, réponds directement ».
- **Une commande est « introuvable » après son installation** : ferme et rouvre la session, puis
  « continue l'installation ».
- **La transcription ne marche pas** : la clé Groq n'est pas vue. Refais l'étape 1 du §2, puis
  quitte et relance Claude Desktop.
- **La transcription écrit mal un nom** : ajoute-le dans ton `brand.md`, ligne « Noms propres ».
- **La relecture ne s'ouvre pas** : le hub ne tourne pas. Dis « ouvre la relecture ».
- **« Copier le message notes » ne copie rien** : le navigateur refuse le presse-papiers ; clique
  « Télécharger .json » et dis à Claude Code où est le fichier.
- **La relecture paraît de basse qualité** : c'est la version de contrôle. La vidéo finale
  (`-master.mp4`) est rendue en qualité publication.
- **Un rendu échoue à la fin avec EPERM** : le fichier visé est ouvert dans le hub. Demande un
  rendu sous un nouveau numéro de version.
- **Le rendu est lent** : ferme Chrome et les applications lourdes ; c'est le processeur qui rend.
- **La preview saccade** : plusieurs vidéos décodées en même temps (détourage, fond flouté). Dis-le
  à Claude Code : une seule couche vidéo à la fois.
- **Le détourage plante (« DLL initialization routine failed »)** : runtime Visual C++ à mettre à
  jour (§3, point 6).
- **Le détourage bave** (halo sur les cheveux, meubles collés aux épaules) : rush trop compressé
  ou fond encombré. Fond vert au prochain tournage, ou pas de fond.
- **Les sous-titres touchent le visage** : dis-le dans la relecture ; Claude Code remonte ou
  descend leur hauteur.
- **Le son paraît bas sur les réseaux** : publie le `-master.mp4`, pas la version de contrôle.
- **La mise à jour s'arrête sur un conflit** : tu as modifié un fichier du moteur (§7). Rien n'est
  perdu ; dis à Claude Code si tu gardes ta version ou celle du pack.
