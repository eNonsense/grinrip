# Grinrip : plan de réalisation

Référence fonctionnelle : [grinrip.md](grinrip.md).
Chaque étape produit un module court et un moyen de le tester. On ne passe à l'étape suivante que lorsque les tests de l'étape en cours passent.

## Arborescence visée

```
grinrip/
├── grinrip.md            brief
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

## Frontend de configuration

Éditeur graphique de `~/.grinrip_config` (voir « Frontend de configuration » dans le brief). Décisions :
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
