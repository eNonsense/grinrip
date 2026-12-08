# Grinrip : plan de réalisation

Le plan compte deux versions :
- **Version 0, preuve de concept (étapes 0 à 18)** : grinrip sur Linux Mint Xfce, lancé depuis les sources. Référence : [docs/poc-design.md](docs/poc-design.md).
- **Version 1, paquet Debian (étapes 19 à 31)** : grinrip installable sur les distributions basées sur Debian, sur plusieurs bureaux. Référence : [docs/package.md](docs/package.md), en plus de poc-design.md.

Chaque étape produit un module court et un moyen de le tester. On ne passe à l'étape suivante que lorsque les tests de l'étape en cours passent.

# Version 0 : preuve de concept

## Arborescence visée

Arborescence de la version 0. Depuis l'étape 20, les modules sont rangés en sous-paquets : voir cette étape.

```
grinrip/
├── docs/
│   ├── poc-design.md     brief de la preuve de concept (ancien grinrip.md)
│   └── package.md        brief de la version 1
├── PLAN.md               ce plan
├── CLAUDE.md             conventions du projet
├── src/
│   ├── grinrip.py        point d'entrée : grinrip.py check | setup | rip <point de montage>
│   └── grinrip/
│       ├── __init__.py
│       ├── cli.py        lecture des arguments, aiguillage vers les commandes
│       ├── config.py     lecture et création de ~/.grinrip_config
│       ├── config_template.py  texte du fichier par défaut (source des valeurs par défaut)
│       ├── config_values.py    lecture typée des valeurs (nombres, oui/non, langues…)
│       ├── deps.py       vérification des dépendances
│       ├── check.py      commande check : affichage de l'état de la configuration et des dépendances
│       ├── install.py    commande setup : dépendances, thunar-volman, configuration
│       ├── xfconf.py     lecture et écriture des réglages Xfce (xfconf-query)
│       ├── volman.py     lancement automatique par thunar-volman, sauvegarde et restauration
│       ├── disc.py       détection d'un DVD vidéo, nom du volume, éjection
│       ├── ui.py         interface graphique : question, progression, erreur
│       ├── dialogs.py    fenêtres GTK : question avec décompte, message d'erreur
│       ├── progress_window.py  fenêtre de progression GTK (processus à part)
│       ├── scan.py       analyse du DVD avec HandBrakeCLI --scan --json
│       ├── scan_report.py  commande scan : résumé des pistes (diagnostic)
│       ├── langcodes.py  codes de langue à trois lettres (DVD) → deux lettres
│       ├── titles.py     choix des titres à ripper : film principal ou épisodes d'une série
│       ├── tmdb.py       recherche de la langue d'origine sur TMDb
│       ├── language.py   choix de la VO (TMDb puis déduction depuis les pistes)
│       ├── tracks.py     sélection des pistes audio (et réunion avec les sous-titres)
│       ├── subtitles.py  sélection des sous-titres, dont les pistes « forcés » par langue audio
│       ├── naming.py     nom du fichier de sortie (numéro si déjà existant)
│       ├── encode_command.py  construction de la commande HandBrakeCLI
│       ├── encode.py     exécution de l'encodage, progression, annulation, fichier .part
│       ├── hb_preset.py  preset de la configuration, réimporté sans sa recherche automatique des sous-titres forcés
│       ├── forced_search.py  recherche des sous-titres forcés par HandBrake, une passe par langue audio
│       ├── transfer.py   copie vers le disque réseau (rsync, scp ou sftp) et vérification du dossier distant
│       ├── encode_jobs.py  encodage de tous les titres, fenêtre de progression
│       ├── delivery.py   fin du rip : copie des films, ouverture du dossier des films
│       ├── read_progress.py  avancement d'une copie, lu dans /proc/PID/fdinfo
│       ├── config_writer.py  modification en place de ~/.grinrip_config (étape 14)
│       ├── config_fields.py  description des réglages pour l'éditeur (étape 15)
│       ├── config_window.py  fenêtre GTK de configuration, onglets (étape 16)
│       ├── config_widgets.py champs GTK selon le type de réglage (étape 16)
│       ├── network_places.py disques SFTP montés ou en favori dans Thunar, pour préremplir la copie
│       ├── config_checks.py  tests de la clé TMDb et du disque réseau (étape 17)
│       ├── check_button.py   bouton « Tester » et son résultat, test hors du fil de l'interface (étape 17)
│       ├── desktop.py    entrée de menu, icône et lancement détaché de l'éditeur (étape 18)
│       ├── disc_scan.py  analyse écartée si le DVD est démonté entre-temps (lecteur qui le recharge)
│       ├── refusals.py   mémoire du dernier « Non » : DVD remonté non reproposé
│       └── rip.py        enchaînement du scénario complet
└── tests/
    ├── fixtures/         sorties HandBrakeCLI enregistrées, faux DVD
    └── test_*.py         un fichier de test par module
```

Lancement des tests : `python3 -m unittest discover -s tests -t .` depuis la racine du projet.

## Étapes

### Étape 0 : squelette

- Créer l'arborescence, `src/grinrip.py`, `cli.py` avec les trois sous-commandes vides.
- **Test :** `python3 src/grinrip.py --help` affiche les sous-commandes ; `python3 -m unittest` s'exécute sans erreur (aucun test).

### Étape 1 : configuration (`config.py`)

- Valeurs par défaut de tous les réglages du brief : destination, preset, langues de sous-titres, clé API TMDb, délai de la boîte de dialogue (30 s), copie SFTP (désactivée, hôte, chemin distant, méthode rsync ou scp).
- Lecture du fichier INI avec `configparser` ; les valeurs absentes prennent la valeur par défaut.
- Écriture du fichier commenté avec les valeurs par défaut s'il n'existe pas ; jamais d'écrasement d'un fichier existant.
- **Test (unitaire) :** avec un `HOME` temporaire : création du fichier, relecture, valeur modifiée à la main prise en compte, fichier existant non écrasé.

### Étape 2 : vérification des dépendances (`deps.py`, commande `check`)

- Vérifier la présence de : `HandBrakeCLI`, PyGObject et GTK 3, `eject`, `xfconf-query`, `thunar-volman`, `libdvdcss` (déchiffrement des DVD du commerce), et, si la copie SFTP est activée, `rsync` ou `scp`.
- Pour chaque manque, indiquer le paquet à installer (par exemple `handbrake-cli`, `libdvd-pkg`).
- Code de sortie non nul si une dépendance obligatoire manque.
- **Test (unitaire) :** avec un `PATH` contrôlé, détection d'un outil présent et d'un outil absent.
- **Test (manuel) :** sur ce PC, `grinrip.py check` doit signaler l'absence de `handbrake-cli` (constatée le 07/12/2026).

### Étape 3 : installation (`install.py`, commande `setup`)

- Lancer la vérification de l'étape 2. S'il manque des paquets, afficher la commande `sudo apt install …` et demander confirmation avant de l'exécuter.
- Configurer thunar-volman avec `xfconf-query` (canal `thunar-volman`) :
  - canal `thunar` : `/misc-volume-management` à `true` (gestion des volumes par Thunar) ;
  - `/automount-media/enabled` et `/autoplay-video-cds/enabled` à `true` ;
  - `/autoplay-video-cds/command` = `python3 <chemin>/src/grinrip.py rip %m` (`%m` : point de montage).
  - Sauvegarder les anciennes valeurs dans `~/.local/state/grinrip/xfconf-backup.json` pour pouvoir les restaurer (`setup --undo`). Une sauvegarde existante n'est jamais remplacée.
- Écrire `~/.grinrip_config` s'il n'existe pas (étape 1).
- Créer le dossier de destination.
- **Test (manuel) :** `xfconf-query -c thunar-volman -p /autoplay-video-cds/command` affiche la commande grinrip ; `setup --undo` restaure les valeurs d'origine ; un second `setup` ne change rien.

### Étape 4 : détection du disque (`disc.py`)

- DVD vidéo : présence du dossier `VIDEO_TS` au point de montage ; sinon (CD audio, disque de données), arrêt silencieux.
- Nom du volume : étiquette du système de fichiers (`lsblk -no LABEL`), nettoyée pour servir de nom de fichier.
- Périphérique : lu dans `/proc/self/mounts` à partir du point de montage.
- Éjection : `eject <périphérique>`.
- **Test (unitaire) :** faux points de montage dans `tests/fixtures` (avec et sans `VIDEO_TS`), nettoyage des noms de volume.
- **Test (manuel) :** avec un vrai DVD, puis un CD.

### Étape 5 : boîtes de dialogue (`ui.py`)

- Toute l'interface est en GTK 3 (PyGObject) ; zenity, utilisé d'abord, ne savait pas afficher de décompte.
- Question « Ripper ce DVD ? » avec les boutons Oui et Non et un décompte des secondes restantes (30 s par défaut) : le dépassement du délai vaut acceptation.
- Fenêtre de progression alimentée par l'encodage, avec estimation du temps restant ; « Annuler » demande confirmation.
- Message d'erreur.
- **Test (manuel) :** une commande de démonstration cachée (`grinrip.py demo-ui`) affiche chaque fenêtre ; vérifier Oui, Non et l'absence de réponse.

### Étape 6 : analyse du DVD (`scan.py`)

- `HandBrakeCLI --input <point de montage> --scan --main-feature --json`, puis extraction du titre principal, de ses pistes audio (langue, canaux, attributs dont « commentaire ») et de ses sous-titres (langue, attributs : forcés, malentendants).
- À vérifier sur de vrais DVD : comment HandBrake signale les pistes de commentaires et les sous-titres pour malentendants.
- **Test (unitaire) :** sur des sorties JSON enregistrées depuis plusieurs DVD réels, placées dans `tests/fixtures`.
- **Test (manuel) :** `grinrip.py scan <point de montage>` (commande de diagnostic) affiche le résumé des pistes.

### Étape 6 bis : choix des titres (`titles.py`)

- L'analyse renvoie tous les titres et le n° du film principal.
- DVD de série : au moins deux titres ≥ 20 min (réglage `episode_min_minutes`), sans doublons (même durée à 2 s près) ni titres de moins de la moitié du plus long → tous ces titres ; sinon, le film principal.
- Logique pure.
- **Test (unitaire) :** film seul, film + making-of, série, faux titres en double (DVD protégé), DVD réel enregistré (deux épisodes).

### Étape 7 : langue d'origine (`tmdb.py`, `language.py`)

- `tmdb.py` : recherche par nom de volume nettoyé, retour du champ `original_language` ; aucune erreur réseau ne doit interrompre le rip.
- `language.py` : TMDb, puis déduction depuis les pistes selon les règles du brief.
- **Test (unitaire) :** tous les cas de déduction du brief (fr+ko, fr+en+es, fr+en, fr seul, aucune des deux, langue TMDb absente du disque) ; TMDb simulé (réponse trouvée, introuvable, erreur réseau).
- **Test (manuel) :** une recherche réelle avec une clé API.

### Étape 8 : sélection des pistes (`tracks.py`)

- Audio : VO en premier et par défaut, français en second, cas « VO française », cas « pas de français », exclusion des commentaires, de l'audiodescription et du 5.1 avec son exception par langue.
- Sous-titres : français, anglais, puis versions pour malentendants ; forcés conservés ; aucune piste par défaut.
- Logique pure, sans appel externe.
- **Test (unitaire) :** un test par règle du brief ; c'est l'étape la plus couverte.

### Étape 9 : nom du fichier (`naming.py`)

- `<destination>/<NOM_DU_VOLUME>.mkv` (`_E01`, `_E02`… pour les épisodes), puis `-2`, `-3`… si le fichier existe.
- **Test (unitaire) :** dans un dossier temporaire.

### Étape 10 : encodage (`encode.py`)

- Construction de la commande HandBrakeCLI : preset « Fast 1080p30 », conteneur MKV, H.264, pistes audio en stéréo, sous-titres VobSub, `--title <n°>` (titre choisi à l'étape 6 bis), sous-titres forcés, aucun sous-titre par défaut.
- Un encodage par titre pour les DVD de série ; la progression indique l'épisode en cours.
- Exécution avec lecture de la progression (pourcentage) transmise à `ui.py`.
- Option de test `--extrait <secondes>` (via `--stop-at`) pour n'encoder que le début du film.
- **Test (unitaire) :** la commande construite pour des pistes données.
- **Test (manuel) :** encodage d'un extrait de 60 s, puis vérification des pistes avec `ffprobe` ou VLC.

### Étape 11 : scénario complet (`rip.py`, commande `rip`)

- Enchaînement : DVD vidéo ? → question → analyse → VO → pistes → nom → encodage → éjection ; en cas d'erreur : éjection et message.
- Journal dans `~/.cache/grinrip/grinrip.log` pour diagnostiquer les lancements automatiques.
- **Test (manuel) :** `grinrip.py rip <point de montage>` à la main, puis insertion d'un DVD pour vérifier le lancement par thunar-volman ; tester le refus (« Non ») et une erreur provoquée.

### Étape 12 : copie SFTP (`transfer.py`)

- Si activée : `rsync -e ssh`, `scp` ou `sftp` (envoi en `.part` puis renommage) vers `hôte:chemin`, par clé SSH, après l'encodage ; le fichier local est conservé ; un échec de copie est signalé sans perdre le fichier.
- **Test (unitaire) :** la commande construite.
- Après la reconnaissance et l'analyse du DVD, avant la question : vérification que le dossier distant est joignable (`sftp` + `cd`, ou `ssh test -d` pour rsync) ; sinon échec, avec un message qui propose de désactiver la copie ou de corriger ses paramètres.
- Étape finale facultative (`open_destination`, activée par défaut) : ouverture du dossier des films dans Thunar, distant (`sftp://hôte/chemin`) si la copie a réussi, local sinon.
- **Test (manuel) :** copie vers `localhost` ou vers le disque réseau réel.

### Étape 13 : validation sur d'autres DVD

À faire une fois toutes les étapes développées. Pour chaque DVD : `grinrip.py scan <point de montage>`, enregistrer la sortie brute de HandBrakeCLI dans `tests/fixtures/`, ajouter un test, puis faire un rip complet.

- Film avec piste de commentaires : vérifier que HandBrake la signale (attribut `Commentary`).
- Film avec sous-titres pour sourds et malentendants : vérifier l'attribut `ClosedCaption`.
- Film avec sous-titres forcés (passages en langue étrangère, par exemple une scène en elfique) : vérifier que la piste « (forcés) » de la VO contient bien ces sous-titres et s'affiche d'office dans VLC et sur la TV, et que celle du français s'affiche quand on la choisit.
- Film avec piste d'audiodescription : vérifier l'attribut `VisuallyImpaired`.
- Film avec piste 5.1 : vérifier le nombre de canaux et la conversion en stéréo.
- Film en VO non anglaise (espagnol, coréen…) et film français : vérifier la langue d'origine (TMDb et déduction).
- DVD de série : vérifier la détection des épisodes ; DVD protégé à faux titres : vérifier les doublons.
- Sous-titres forcés dans une piste dédiée, non marquée (Deadpool, pistes 15 à 22) : recherche de HandBrake lancée par grinrip pour chaque langue audio, avant l'encodage ; vérifier les pistes « (forcés) » au visionnage.
- DVD rechargé par le lecteur pendant l'analyse (Deadpool : démonté puis remonté, grinrip relancé) : pas de seconde question après « Non », analyse tronquée écartée.
- Film avec making-of de plus de 20 min : vérifier qu'il n'est pas pris pour un épisode.
- CD audio et disque de données : vérifier que grinrip s'arrête sans rien demander.

## Éditeur de configuration

Éditeur graphique de `~/.grinrip_config` (voir « Éditeur de configuration » dans le brief). Décisions :
- lancement par une entrée du menu des applications, par la commande `grinrip.py config` et par un bouton « Modifier la configuration » dans les messages d'erreur qui en dépendent ;
- enregistrement par modification en place : seules les lignes des réglages modifiés changent, commentaires et ajouts manuels sont conservés, une copie de sauvegarde est faite avant ;
- fenêtre à onglets, un par section du fichier ;
- boutons « Tester » pour la clé TMDb et pour le disque réseau.

### Étape 14 : écriture de la configuration (`config_writer.py`)

- Fonction pure : texte du fichier + réglages modifiés → nouveau texte. La valeur est remplacée sur la ligne `clé = valeur` de la bonne section ; un réglage absent est ajouté à la fin de sa section ; une section absente est ajoutée à la fin du fichier. Commentaires, ordre, lignes vides et réglages non modifiés restent identiques, octet pour octet.
- Le nouveau texte est validé avec les règles de `config.py` (lecture depuis un texte) avant toute écriture : une valeur invalide n'est jamais enregistrée.
- Écriture : copie de sauvegarde `~/.grinrip_config.bak`, puis écriture dans un fichier temporaire renommé (jamais de fichier à moitié écrit).
- La règle de CLAUDE.md « ne jamais écraser `~/.grinrip_config` » est précisée : seul l'éditeur le modifie, à la demande explicite de l'utilisateur (« Enregistrer »), en place et après sauvegarde.
- **Test (unitaire) :** commentaires conservés, valeur modifiée, réglage et section ajoutés, valeur invalide refusée sans écriture, sauvegarde créée, fichier absent créé depuis le modèle.

### Étape 15 : description des réglages (`config_fields.py`)

- Pour chaque réglage : section, clé, libellé et aide en français (repris des commentaires du modèle), type de champ (dossier, nombre avec bornes et unité, choix dans une liste, oui/non, liste de langues, texte, clé secrète), et conversion valeur ↔ texte du fichier.
- Logique pure, sans GTK.
- **Test (unitaire) :** chaque réglage du modèle a une description, et inversement ; aller-retour valeur → texte → valeur pour chaque type.

### Étape 16 : fenêtre de configuration (`config_window.py`, `config_widgets.py`)

- Fenêtre GTK avec l'icône Grinrip : un onglet par section (Général, Encodage, Audio, Sous-titres, TMDb, Copie réseau), un champ par réglage avec son aide en infobulle ; boutons « Annuler » et « Enregistrer ».
- Champs : sélecteur de dossier, champ numérique, liste déroulante (vitesse d'encodage, méthode de copie, langues), interrupteur, champ masqué pour la clé TMDb.
- Onglet Copie réseau : les champs sont grisés tant que la copie est désactivée. Un sélecteur propose les disques SFTP montés ou en favori dans Thunar (`network_places.py`) et préremplit serveur, port, dossier et méthode `sftp`. Réglage `port` facultatif (vide : celui de `~/.ssh/config`).
- À l'enregistrement : validation (étape 14) ; en cas d'erreur, message clair et rien n'est écrit. Fermer avec des modifications non enregistrées demande confirmation.
- **Test (unitaire) :** lecture et écriture des valeurs des champs, si un affichage est disponible (test ignoré sinon).
- **Test (manuel) :** modifier chaque type de réglage, enregistrer, relire le fichier (commentaires intacts), puis `grinrip.py check`.

### Étape 17 : boutons de test (`config_checks.py`)

- « Tester la clé TMDb » : recherche d'essai ; distingue clé refusée, réseau indisponible et clé valide.
- « Tester le disque réseau » : même vérification qu'avant un rip (`check_remote`), avec les valeurs saisies, même non enregistrées ; affiche la cause en cas d'échec.
- Les tests tournent hors du fil de l'interface, qui reste réactive ; le bouton est désactivé pendant le test.
- **Test (unitaire) :** messages selon les réponses simulées (refus, absence de réseau, succès).
- **Test (manuel) :** clé TMDb juste puis fausse ; disque réseau joignable puis mauvais dossier.

### Étape 18 : points d'entrée (`cli.py`, `desktop.py`, `ui.py`)

- Commande `grinrip.py config` : ouvre la fenêtre.
- `setup` installe l'entrée de menu « Grinrip – Configuration » (`~/.local/share/applications/`) et l'icône (`~/.local/share/icons/hicolor/scalable/apps/`) ; `setup --undo` les retire.
- Bouton « Modifier la configuration » dans les messages d'erreur liés à la configuration : configuration invalide et disque réseau injoignable. Il lance l'éditeur dans un processus détaché.
- **Test (unitaire) :** contenu du fichier `.desktop`, installation et retrait dans un dossier personnel temporaire, bouton présent seulement pour les erreurs concernées.
- **Test (manuel) :** l'entrée apparaît dans le menu Xfce avec l'icône ; le bouton d'une erreur ouvre l'éditeur.

---

# Version 1 : paquet Debian

La preuve de concept est concluante : grinrip rippe, choisit les pistes, copie sur le disque réseau et se configure dans une fenêtre, sur Linux Mint Xfce. La version 1 en fait un paquet `.deb` pour les distributions et bureaux visés par [docs/package.md](docs/package.md) : Ubuntu, Linux Mint et Debian ; GNOME, Cinnamon, Xfce, KDE Plasma et MATE.

Ordre des étapes : d'abord le socle (conventions, réorganisation, injection de dépendances), qui ne change aucun comportement ; puis la langue (anglais, traduction) ; puis la compatibilité (lancement, gestionnaire de fichiers, fenêtres) ; enfin le paquet et ses tests. L'environnement de test déporté (VM de bureau sur un autre PC) est mis en place le plus tard possible, juste avant la publication (étape 30) : jusque-là, tout se teste sur le PC de développement (tests unitaires, conteneurs, Xfce et vrais DVD), et les vérifications manuelles sous les autres bureaux sont regroupées à l'étape 30. L'étape 13 (validation sur d'autres DVD) reste ouverte et se poursuit avec la version 1 (étape 29).

## Tâches prioritaires (avant l'étape 19)

- **Dépôt GitHub :** créer un dépôt GitHub pour grinrip et y pousser les branches `main`, `develop`, `v0` et les étiquettes. État au 09/12/2026 : pas de dépôt distant ; `gh` n'est pas installé sur le PC de développement (paquet `gh` disponible, installation par `sudo` à confirmer) ; aucune clé SSH de ce PC n'est enregistrée sur GitHub. À décider : dépôt public ou privé, compte propriétaire, adresse e-mail des commits (aujourd'hui l'adresse professionnelle, qui deviendrait visible dans un dépôt public).
- **Développement sur myserver :** faire les développements sur myserver. Le compte existant y est limité au SFTP : il faudra un compte avec un shell (ou au moins git) et y installer les outils (Python 3.12, git, HandBrakeCLI pour les essais).

## Socle

### Étape 19 : passage à la version 1

- Fait : la preuve de concept est figée sur la branche `v0`, étiquetée `v0.9.0` ; `main` ne reçoit que les versions publiées ; le développement se fait sur `develop`.  `v0` est fusionnée dans `develop`, dont l'historique contient ainsi l'étiquette `v0.9.0`.
- Mise à jour de CLAUDE.md : commentaires et manuels en anglais, messages de l'application traduits avec gettext, messages de commit en anglais ; poc-design.md, PLAN.md et CLAUDE.md restent en français ; le paquet remplace la commande `setup`.
- Numéro de version dans `grinrip/__init__.py` : `1.0.0.dev0` (affiché par `--version`).
- **Test :** `python3 src/grinrip.py --version` affiche la nouvelle version ; tous les tests passent.

### Étape 20 : modules regroupés par domaine

Réorganisation sans changement de comportement : les modules sont rangés dans des sous-paquets, les tests suivent la même arborescence (`tests/<sous-paquet>/test_<module>.py`, données dans `tests/fixtures/`, chemin partagé par `tests/__init__.py`).

```
src/grinrip/
├── __init__.py         numéro de version
├── cli.py              lecture des arguments, aiguillage vers les commandes (assemblera les services, étape 21)
├── rip.py              enchaînement du scénario complet
├── config/             ~/.grinrip_config
│   ├── settings.py       lecture et création (ancien config.py)
│   ├── template.py       texte du fichier par défaut
│   ├── values.py         lecture typée des valeurs
│   ├── writer.py         modification en place
│   ├── fields.py         description des réglages pour l'éditeur
│   └── checks.py         tests de la clé TMDb et du disque réseau
├── disc/               le disque
│   ├── drive.py          DVD vidéo ou non, périphérique, nom du volume, éjection (ancien disc.py)
│   ├── scan.py           analyse avec HandBrakeCLI --scan --json
│   ├── checked_scan.py   analyse écartée si le DVD est démonté entre-temps (ancien disc_scan.py)
│   ├── report.py         commande scan (ancien scan_report.py)
│   ├── titles.py         film principal ou épisodes
│   └── refusals.py       mémoire du dernier « Non »
├── tracks/             les pistes
│   ├── langcodes.py      codes de langue
│   ├── tmdb.py           langue d'origine sur TMDb
│   ├── language.py       choix de la VO
│   ├── selection.py      sélection des pistes audio (ancien tracks.py)
│   └── subtitles.py      sélection des sous-titres
├── encoding/           l'encodage
│   ├── jobs.py           titres à encoder : pistes et fichier de sortie
│   ├── naming.py         nom du fichier de sortie
│   ├── preset.py         preset sans recherche automatique des sous-titres forcés (ancien hb_preset.py)
│   ├── forced_search.py  recherche des sous-titres forcés
│   ├── command.py        commande HandBrakeCLI (ancien encode_command.py)
│   ├── encode.py         exécution, progression, annulation
│   └── run_jobs.py       encodage de tous les titres (ancien encode_jobs.py)
├── delivery/           fin du rip
│   ├── transfer.py       copie vers le disque réseau
│   ├── read_progress.py  avancement d'une copie
│   ├── network_places.py disques SFTP montés ou en favori
│   └── finish.py         copie des films, ouverture du dossier (ancien delivery.py)
├── system/             le système
│   ├── deps.py, check.py dépendances, commande check
│   ├── logs.py           journal, instance unique
│   ├── desktop.py        entrée de menu, lancement détaché de l'éditeur
│   └── install.py, xfconf.py, volman.py   commande setup (jusqu'à l'étape 27)
└── ui/                 interface GTK 3
    ├── interaction.py    question, progression, erreur (ancien ui.py)
    ├── dialogs.py        fenêtres GTK
    ├── progress_window.py  fenêtre de progression (processus à part)
    ├── config_window.py, config_widgets.py, check_button.py   éditeur de configuration
    ├── demo.py           démonstration des fenêtres (ancien ui_demo.py)
    └── grinrip.svg       icône
```

- Les noms de modules redondants avec leur paquet sont raccourcis (`config/writer.py` plutôt que `config/config_writer.py`) ; un module importé en entier prend son nouveau nom dans le code (`drive.eject`, `interaction.ask_rip`).
- La commande lancée par thunar-volman et l'entrée de menu ne changent pas : `src/grinrip.py` reste le point d'entrée.
- **Test :** tous les tests passent sans autre modification que les imports ; `python3 src/grinrip.py rip <point de montage> --extrait 60` sur un DVD donne le même fichier qu'avant.

### Étape 21 : injection de dépendances

- Chaque outil extérieur est décrit par une interface (`typing.Protocol`) : HandBrakeCLI, lecteur de DVD (montage, éjection), fenêtres, gestionnaire de fichiers, copie réseau, TMDb, horloge.
- `cli.py` assemble les implémentations réelles et les transmet au scénario ; les tests lui donnent des implémentations factices au lieu de remplacer des fonctions avec `mock.patch`.
- L'interface graphique n'est plus appelée que par ses interfaces : le passage futur à GTK 4 ne touchera que le paquet `ui`.
- Réalisation :
  - `services.py` : une interface par outil (`UserInterface` et `Progress`, `Drive`, `HandBrake`, `NetworkCopy`, `FileManager`, `MovieDatabase`) et l'horloge, réunies dans `Services` ;
  - implémentations réelles, à côté des fonctions qu'elles enveloppent : `ui/interaction.py` (`GtkInterface`), `disc/drive.py` (`SystemDrive`), `encoding/handbrake.py` (`HandBrakeCli`), `delivery/ssh_copy.py` (`SshCopy`), `system/file_manager.py` (`Thunar`), `tracks/tmdb.py` (`Tmdb`) ; `cli.py` les assemble (`real_services`) ;
  - `rip.py`, `encoding/run_jobs.py`, `delivery/finish.py` et `disc/checked_scan.py` reçoivent ces services au lieu d'importer les outils ;
  - implémentations factices dans `tests/fakes.py` ; `tests/test_services.py` vérifie que les implémentations réelles et factices ont les méthodes de leur interface, avec les mêmes paramètres.
- **Test :** les tests du scénario (`test_rip.py`) n'utilisent plus `mock.patch` ; tous les tests passent.

## Langue

### Étape 22 : commentaires et manuels en anglais

- Commentaires, docstrings et messages du journal en anglais.
- README en anglais ; manuels éventuels dans `docs/`, à côté des briefs (installation, configuration, disque réseau).
- poc-design.md, PLAN.md et CLAUDE.md restent en français.
- **Test :** tous les tests passent (les messages du journal vérifiés par les tests sont mis à jour).

### Étape 23 : traduction des messages (`i18n.py`)

- Messages de l'application (fenêtres, erreurs, éditeur de configuration, commandes) écrits en anglais dans le code, entourés de `_()` (module `gettext` de Python).
- Traduction française complète dans `po/fr.po`, compilée en `.mo` ; la langue suit celle du système (`LANGUAGE`, `LANG`).
- Recherche des traductions dans `/usr/share/locale` une fois installé, dans le dossier du projet depuis les sources.
- Les commentaires du fichier de configuration créé par grinrip sont traduits aussi.
- **Test (unitaire) :** tous les messages marqués sont dans `fr.po` et traduits ; `LANGUAGE=fr` et `LANGUAGE=en` donnent la bonne langue ; aucun message visible n'échappe à `_()` (recherche des chaînes françaises restées dans le code).
- **Test (manuel) :** l'éditeur de configuration et une erreur provoquée, en français puis en anglais.

## Compatibilité

### Étape 24 : lancement par un service utilisateur (`watcher.py`)

- Petit programme qui surveille udisks par D-Bus (avec Gio, déjà présent via PyGObject) : à l'insertion d'un disque optique, il attend son montage (ou le demande à udisks), puis lance `grinrip rip <point de montage>` dans la session.
- Fichier de service systemd utilisateur (`grinrip.service`), démarré avec la session graphique.
- thunar-volman n'est plus réglé ; `setup` et `setup --undo` restent jusqu'à l'étape 27.
- **Test (unitaire) :** réaction aux événements udisks simulés (DVD vidéo, CD audio, éjection, remontage du même DVD).
- **Test (manuel) :** sur le PC de développement, après `setup --undo`, le service lance grinrip à l'insertion d'un DVD.

### Étape 25 : gestionnaire de fichiers du bureau (`file_manager.py`)

- Ouverture du dossier des films avec le gestionnaire de fichiers du bureau en cours (`XDG_CURRENT_DESKTOP` : Nautilus, Nemo, Caja, Thunar, Dolphin), adresses `sftp://` comprises ; à défaut, l'application par défaut des dossiers, sauf si ce n'est pas un gestionnaire de fichiers (analyseur d'espace disque).
- Sélecteur de disques réseau : en plus des favoris GTK et des montages GVFS, les emplacements de Dolphin (`~/.local/share/user-places.xbel`) et les serveurs de `~/.ssh/config` ; textes sans « Thunar ».
- **Test (unitaire) :** choix du gestionnaire selon le bureau ; lecture d'un fichier `user-places.xbel` et d'un `~/.ssh/config` d'exemple (alias, `Include`, `Host *` écarté).

### Étape 26 : fenêtres selon le bureau

- Barre de titre dessinée par GTK sous GNOME seulement ; barre de titre du système ailleurs.
- Question accompagnée d'une notification du bureau (D-Bus `org.freedesktop.Notifications`) avec les boutons « Ripper » et « Ignorer », pour Wayland ; la réponse par la notification ferme la fenêtre, et inversement ; le décompte s'applique toujours.
- **Test (unitaire) :** notification envoyée et réponses reçues, avec un faux bus ; choix de la barre de titre selon le bureau.
- **Test (manuel) :** sous Xfce (X11), question cachée par une autre fenêtre : la notification permet de répondre. La même vérification sous GNOME (Wayland) est faite à l'étape 30.

## Paquet et tests

### Étape 27 : paquet Debian (`debian/`)

- Dossier `debian/` : `control` (dépendances : `python3`, `python3-gi`, `gir1.2-gtk-3.0`, `handbrake-cli`, `udisks2`, `eject`, `openssh-client` ; recommandés : `libdvd-pkg`, `rsync`), `rules`, `changelog`, `copyright`.
- Installation : programme dans `/usr/share/grinrip`, commande `/usr/bin/grinrip`, entrée de menu et icône dans `/usr/share`, service dans `/usr/lib/systemd/user`, traductions dans `/usr/share/locale`.
- Le paquet active le service pour tous les utilisateurs (`systemctl --global enable`) et le désactive à sa désinstallation.
- Suppression de la commande `setup` et de ce qui ne servait qu'à elle (`install.py`, `xfconf.py`, `volman.py`) ; grinrip crée le fichier de configuration et le dossier des films à la première utilisation ; `grinrip check` explique comment activer `libdvd-pkg`.
- Numéro de version `1.0.0`.
- **Test :** `dpkg-buildpackage` produit `grinrip_1.0.0_all.deb` ; `lintian` ne signale aucune erreur.

### Étape 28 : tests en conteneurs (`tests/containers/`)

- Un fichier de conteneur par distribution visée (Ubuntu 24.04 et 26.04, Linux Mint 22, Debian 13) et un script qui, dans chacun, construit le paquet, l'installe avec `apt install ./grinrip_*.deb` et lance `grinrip check` et les tests unitaires.
- podman sur le PC de développement (son installation demande `sudo` : à confirmer).
- **Test :** le script réussit dans les quatre conteneurs.

### Étape 29 : validation sur le PC de développement

- Sur le PC de développement : `grinrip.py setup --undo` (ancien réglage de thunar-volman et entrée de menu retirés), puis installation du paquet.
- Rips complets de vrais DVD, dont ceux de l'étape 13 encore à faire : Deadpool (sous-titres forcés dans une piste dédiée, à vérifier au visionnage), DVD protégés, DVD de série.
- **Test :** le paquet installé rippe de vrais DVD de bout en bout sur le PC de développement.

### Étape 30 : VM de bureau (autre PC, sous Linux)

- KVM/QEMU et libvirt sur le PC de test ; une VM par couple distribution et bureau visé (Ubuntu GNOME ; Mint Cinnamon, Xfce et MATE ; LMDE Cinnamon ; Debian GNOME et KDE Plasma), avec un instantané de l'installation propre.
- DVD de test en image ISO, sans protection : fabriqué à partir d'un dossier `VIDEO_TS` (avec, si possible, une piste audio étrangère et des sous-titres forcés, pour tester la recherche).
- Script qui revient à l'instantané, installe le paquet, insère le DVD virtuel (`virsh change-media`) et capture l'écran (`virsh screenshot`).
- Liste de contrôle par VM : lancement automatique, question et notification (question cachée par une autre fenêtre, sous Wayland), encodage, ouverture du dossier, éditeur de configuration et sélecteur de disques réseau, traduction.
- Les défauts trouvés sont corrigés sur `develop`, puis revérifiés sur le PC de développement (étape 29) et dans la VM concernée.
- **Test :** la liste de contrôle est remplie pour les sept VM.

### Étape 31 : publication

- Fusion de `develop` dans `main`, étiquette git `v1.0.0` et publication du fichier `.deb` en téléchargement.
- **Test :** les étapes 28 (conteneurs), 29 (PC de développement) et 30 (VM) sont validées avec le paquet de la version 1.0.0, avant sa publication.
