# Grinrip

Grinrip est un programme qui rippe automatiquement les films sur DVD, sur un PC sous Linux Mint (bureau Xfce).
La configuration système de référence est celle du PC sur lequel tu t'exécutes.

## Scénario

### Déroulement d'un rip

1. **Lancement.** Une session Xfce est ouverte. Quand un DVD vidéo est inséré, le gestionnaire de volumes d'Xfce (thunar-volman, réglage « Lancer une commande à l'insertion d'un DVD vidéo ») lance grinrip. Grinrip s'exécute ainsi dans la session de l'utilisateur et peut afficher des fenêtres.
2. **Vérification du disque.** Grinrip vérifie qu'il s'agit d'un DVD vidéo, et non d'un CD audio ou d'un disque de données. Sinon, il s'arrête sans rien afficher.
   Les étapes 3 et 4 (la préparation) peuvent durer une minute ou plus : montage d'un DVD protégé, lecture des titres, réseau. Pendant ce temps, une fenêtre « Préparation du DVD » montre qu'il se passe quelque chose : le disque de l'icône de grinrip, son reflet vert qui tourne, et l'étape en cours (lecture du DVD, recherche sur TMDb). Son bouton « Ignorer », ou sa fermeture, vaut un « Non » à la question : la lecture du DVD s'interrompt, grinrip s'arrête sans éjecter le DVD et ne repose pas la question si le lecteur le remonte. La fenêtre se ferme avant la question, et dès qu'une erreur survient.
3. **Analyse.** Grinrip lit la liste des titres du DVD.
4. **Recherche du film.** Grinrip cherche le film sur TMDb : son titre en français, son année et sa langue d'origine (VO). Il en déduit le nom du fichier, la VO et s'il s'agit d'un film ou d'une série, puis choisit les titres à ripper (voir « Format du fichier et destination », « Pistes audio » et « Choix des titres »).
5. **Question.** Une fenêtre propose de ripper le DVD, avec les boutons « Oui » et « Non » et un décompte des secondes restantes. Pour un DVD de série, elle indique le nombre d'épisodes trouvés.
   - Une liste déroulante modifiable « Nom du fichier » montre le nom proposé par TMDb et offre aussi le nom du volume ; l'utilisateur peut encore taper un autre nom. TMDb se trompe parfois (pour le volume « STAR_WARS_EPISODE_VI », son premier résultat est le film de 1977). Dès qu'on ouvre la liste ou qu'on écrit dans le champ, le décompte s'arrête : le rip attend la réponse. Un champ vidé garde le nom proposé.
   - Sans réponse au bout de 30 secondes (durée réglable), le rip démarre sous le nom proposé.
   - Sur « Non », ou si la fenêtre est fermée, grinrip s'arrête sans éjecter le DVD.
   - Si la fenêtre ne peut pas s'afficher (pas d'affichage graphique), le rip démarre, comme en l'absence de réponse.
6. **Encodage.** Pour chaque titre, grinrip cherche d'abord les sous-titres forcés de chaque langue audio gardée qui n'a pas de piste de forcés marquée sur le DVD, puis encode la vidéo et l'audio du titre, enfin lit ses sous-titres sur le DVD et les ajoute au film (voir « Sous-titres forcés » et « Sous-titres lus sur le DVD »).
7. **Éjection.** Une fois tous les titres encodés, le DVD est éjecté. En cas d'échec, grinrip réessaie deux fois, à 3 secondes d'intervalle : juste après le rip, le bureau peut encore occuper le DVD. Le message d'erreur de `eject` va dans le journal.
8. **Copie.** Si la copie vers un disque réseau est activée, les films y sont copiés.
9. **Ouverture du dossier.** Si le réglage `open_destination` est activé (c'est le cas par défaut), le dossier des films s'ouvre dans le gestionnaire de fichiers Thunar : celui du disque réseau si la copie a réussi, sinon le dossier local. Thunar est appelé directement, et non par `xdg-open`, qui peut confier les dossiers à un autre programme (sur ce PC, l'analyseur d'espace disque).

En résumé : DVD vidéo ? → fenêtre de préparation : analyse, recherche du film (nom, langue d'origine) → question → pour chaque titre : recherche des sous-titres forcés, encodage, lecture des sous-titres → éjection → copie (si activée) → ouverture du dossier (si activée).

### Échecs et cas particuliers

- **Échec du rip :** le DVD est éjecté et une fenêtre indique l'erreur et le journal à consulter. Si l'erreur vient de la configuration (configuration invalide), un bouton « Modifier la configuration » ouvre l'éditeur de configuration.
- **DVD retiré pendant le rip :** si le tiroir s'ouvre pendant la recherche des sous-titres forcés, l'encodage ou la lecture des sous-titres, la fenêtre d'erreur dit que le DVD a été retiré du lecteur, au lieu de l'erreur de HandBrake qui en découle (« code 3 »), et grinrip ne tente pas d'éjecter.
- **Annulation de l'encodage :** grinrip s'arrête sans éjecter le DVD et sans afficher d'erreur.
- **Un seul rip à la fois :** un DVD inséré pendant un rip est ignoré.
- **DVD rechargé par le lecteur :** certains lecteurs « rechargent » un DVD protégé pendant sa lecture. Le système le démonte puis le remonte, et thunar-volman relance grinrip comme pour un nouveau disque (constaté avec le DVD de Deadpool). Grinrip en tient compte :
  - après un « Non », le même DVD remonté dans les 10 minutes n'est pas proposé à nouveau ;
  - après un rip dont l'éjection a échoué, le même DVD remonté par le bureau n'est pas rippé une deuxième fois : grinrip tente seulement de l'éjecter à nouveau. Il redevient proposable dès qu'il a quitté le lecteur, ou au bout de 10 minutes. Par ailleurs, le service de grinrip ne remonte jamais lui-même un DVD qui a déjà été monté depuis son insertion : `eject` le démonte avant d'ouvrir le tiroir, et un montage à ce moment referme le tiroir (constaté sur Linux Mint MATE et Cinnamon, où le film était alors rippé une deuxième fois) ;
  - si le DVD n'est plus monté à la fin de l'analyse, le résultat est écarté, car il peut être tronqué (un titre de 11 secondes a ainsi été pris pour le film). Grinrip s'arrête alors sans message ni éjection, et le lancement qui suit le remontage refait l'analyse.

### Choix des titres

- **Film :** seul le titre principal du DVD est rippé ; les bonus et les menus sont ignorés. Ce titre est désigné par l'option `--main-feature` de HandBrakeCLI, plus fiable que le titre le plus long face aux DVD protégés, qui contiennent de faux titres.
- **DVD de série :** si le DVD contient au moins deux titres d'au moins 20 minutes (durée réglable), ce sont des épisodes. Ils sont tous rippés, chacun dans son propre fichier. Pour écarter les faux épisodes :
  - les titres de même durée (à 2 secondes près) sont des doublons, typiques des DVD protégés : un seul est gardé ;
  - les titres plus courts que la moitié du plus long (making-of, bonus) sont ignorés.
- **Film d'après TMDb :** si TMDb trouve un film (et non une série), seul le titre principal est rippé, même si de longs bonus ressemblent à des épisodes : un film avec deux bonus de plus de la moitié de sa durée passait pour un DVD de série de trois épisodes. Sans résultat TMDb, ou pour une série, la règle des épisodes s'applique.

## Technique

- Le rip est fait avec HandBrakeCLI (paquet `handbrake-cli`) pour la vidéo et l'audio ; les sous-titres sont lus sur le DVD par grinrip avec libdvdread et ajoutés au film par `mkvmerge` (paquet `mkvtoolnix`).
- Le programme doit être facile à lire pour un humain. Il est écrit en Python ; Bash et Perl sont à éviter.
- Toute l'interface graphique (question, progression, erreurs, configuration) est en GTK 3, la bibliothèque graphique d'Xfce, via PyGObject.
- Toutes les fenêtres portent l'icône de grinrip (`src/grinrip/ui/grinrip.svg`) : un DVD au large sourire, avec la faux de la Faucheuse derrière lui. Elle apparaît dans la barre des tâches, à gauche du titre de chaque fenêtre, et à la place du « ? » dans la question.

### Fenêtre de progression

- Elle tourne dans un processus à part, pour rester réactive pendant l'encodage. Les titres d'un DVD de série partagent une seule fenêtre.
- Elle montre l'étape en cours de chaque titre : recherche des sous-titres forcés (par langue), encodage, lecture des sous-titres sur le DVD. Chaque recherche et la lecture des sous-titres comptent chacune pour 10 % de la barre du titre, l'encodage pour le reste.
- Elle affiche une estimation du temps restant, calculée par grinrip étape par étape, car les étapes n'avancent pas au même rythme :
  - les recherches et la lecture des sous-titres relisent le titre entier sur le DVD : leur durée est la taille du titre divisée par la vitesse de lecture du lecteur, mesurée pendant ces étapes (environ 9 Mo/s par défaut, avant toute mesure) ;
  - l'encodage avance à la vitesse mesurée depuis son début ; pour les titres suivants d'un DVD de série, cette vitesse est rapportée à leur durée ;
  - tant que l'encodage du premier titre n'a pas commencé, sa vitesse est inconnue : la fenêtre l'indique au lieu d'une estimation.
- Le bouton « Annuler » demande confirmation, puis arrête l'encodage et supprime le fichier en cours.

### Installation et commandes

Le programme s'appelle `src/grinrip.py` et propose plusieurs commandes :
- `check` vérifie les dépendances et le fichier de configuration, et donne la commande `apt` pour installer ce qui manque.
- `setup` installe grinrip :
  - il crée le fichier de configuration s'il n'existe pas ;
  - il propose d'installer les dépendances manquantes (aucune commande `sudo` n'est lancée sans confirmation) ;
  - il règle thunar-volman, en sauvegardant l'ancien réglage ;
  - il crée le dossier de destination ;
  - il installe l'entrée de menu « Grinrip – Configuration » et son icône, dans `~/.local/share`.

  `setup --undo` restaure l'ancien réglage de thunar-volman et retire l'entrée de menu.
- `config` ouvre la fenêtre de configuration.
- `rip <point de montage>` rippe le DVD : c'est la commande lancée par thunar-volman. L'option `--extrait SECONDES` n'encode que le début de chaque titre, pour faire un essai.
- `scan <point de montage>` affiche les titres et les pistes du DVD, et ce qui serait rippé, sans rien encoder (diagnostic).

Toutes les commandes acceptent `--config FICHIER` pour utiliser un autre fichier de configuration.

Dépendances : HandBrakeCLI, libdvdcss (paquet `libdvd-pkg`, pour les DVD protégés), PyGObject et GTK 3, `lsblk`, `eject`, `xfconf-query`, thunar-volman, Thunar si `open_destination` est activé, ainsi que `sftp`, `scp` ou `rsync` et `ssh`, selon la méthode de copie.

### Journal et fichiers de travail

- Le journal du rip est écrit dans `~/.cache/grinrip/grinrip.log` : DVD, titres choisis, langue d'origine, pistes gardées, sous-titres forcés trouvés, fin de chaque encodage, éjection, copie.
- Dans le même dossier : `handbrake.log` reçoit la sortie de HandBrakeCLI, `transfer.log` celle de la copie. On y trouve aussi les fichiers de travail : `preset.json` (preset utilisé, voir « Sous-titres forcés ») et `refused.json` (dernier DVD refusé).
- Pendant l'encodage, le film est écrit sous le nom `NOM.mkv.part` et ne prend son nom final qu'une fois terminé. En cas d'échec ou d'annulation, ce fichier est supprimé.

## Réglages

- En l'absence de choix explicite dans ce document, les options d'encodage par défaut de HandBrake conviennent.
- Les réglages sont dans le fichier `~/.grinrip_config`, au format INI. S'il n'existe pas, grinrip le crée avec les valeurs par défaut, accompagnées de commentaires. Un fichier existant n'est jamais écrasé.
- Tous les réglages décrits dans ce document doivent, autant que possible, être modifiables facilement dans ce fichier.
- Un réglage absent du fichier reprend sa valeur par défaut. Un réglage ou une section inconnus (une faute de frappe, par exemple) provoquent une erreur avec un message clair, au lieu d'être ignorés.

### Format du fichier et destination

- Le film est enregistré au format MKV, encodé en H.264, avec un son stéréo.
- La résolution est limitée à 1080p et la cadence à 30 images par seconde, sans agrandissement : une source plus petite ou plus lente garde sa résolution et sa cadence.
- Le dossier de destination par défaut est `~/Vidéos/grinrip`.
- Le fichier porte le titre du film en français et son année, trouvés sur TMDb : `Affreux, sales et méchants (1976).mkv`. Le nom du volume du DVD peut être trompeur (« Affreux_DVD », « SHANG-CHI_AND_TLO T T R ») ; l'année départage les homonymes et les remakes, et les médiathèques (Jellyfin, Kodi, Plex) reconnaissent ce format. TMDb donne le titre original quand il n'a pas de traduction.
- Sans résultat TMDb (pas de clé, pas de réseau, film introuvable), le fichier porte le nom du volume du DVD. Dans les deux cas, le nom proposé peut être corrigé dans la question.
- Les caractères interdits dans un nom de fichier, ici ou sur un partage Windows, sont remplacés : « : » devient « - » (`Star Wars - Épisode VI…`), « / », « \ » et « | » deviennent « - », et `* ? " < >` disparaissent.
- Pour un DVD de série, le numéro de l'épisode sur le disque est ajouté (`Titre (année) - E01.mkv`, `Titre (année) - E02.mkv`…) : ce sont les épisodes du disque, pas de la saison, que le DVD n'indique pas. Si un fichier du même nom existe déjà, un numéro est ajouté (par exemple `Titre (année)-2.mkv`).
- La rapidité de l'encodage prime sur le taux de compression. Le preset HandBrake (« Fast 1080p30 » par défaut) et la vitesse de l'encodeur (`fast` par défaut ; `veryfast`, `ultrafast`…) sont des réglages.

### Pistes audio

#### Langue d'origine

Grinrip détermine la langue d'origine (VO) du film :

1. Il cherche le film dans une base de données en ligne, TMDb, à partir du nom du volume du DVD, et en récupère la langue d'origine (avec le titre et l'année qui nomment le fichier). Grinrip livre sa propre clé d'accès à TMDb, une clé d'application, comme le font Kodi ou Jellyfin : la recherche marche sans aucune démarche de l'utilisateur. Une clé personnelle, réglage facultatif, la remplace si TMDb refuse un jour la clé de grinrip. Les conditions de TMDb imposent de le citer : une mention et son logo dans une section « À propos ». Si la recherche renvoie plusieurs films ou séries (un film et son remake, par exemple), il retient le premier dont la langue d'origine est présente sur le DVD, ceux dans la langue de doublage ne venant qu'ensuite : presque tous les DVD vendus en France ont une piste française, ce qui ne dit rien du film (pour le volume « Affreux_DVD », « Les Affreux », film français, venait avant « Affreux, sales et méchants », film italien).
2. Si la recherche échoue (pas de réseau, film introuvable) ou si la langue trouvée n'est pas sur le DVD, il la déduit des pistes audio du disque :
   - si une langue autre que le français et l'anglais est présente, c'est la VO (la première dans l'ordre du disque, s'il y en a plusieurs) ;
   - sinon, si l'anglais est présent, c'est la VO ;
   - sinon, si le français est présent, c'est la VO ;
   - sinon, la VO est la langue de la première piste du disque.

#### Pistes gardées

- La piste en VO est placée en premier et marquée « par défaut » : c'est celle que le lecteur joue au démarrage.
- La piste en français est placée en second.
- Si la VO est le français, seule la piste en français est gardée.
- S'il n'y a pas de piste en français, on garde la VO et, en second, la piste en anglais, si elle existe et n'est pas déjà la VO.
- Le français (langue de doublage) et l'anglais (langue de repli) sont des réglages.
- Les pistes d'audiodescription (pour malvoyants) et les pistes de commentaires sont écartées.
- Pour chaque langue, grinrip garde la première piste dans l'ordre du DVD : la bande-son principale vient en premier, une piste suivante de la même langue est souvent un commentaire que rien ne signale. Sur le DVD d'Easy Rider, la piste anglaise 5.1 est suivie d'une piste anglaise stéréo qui est un commentaire, sans marque ni dans son nom ni dans ses attributs ; l'ancienne règle, qui préférait une piste stéréo à une piste 5.1, gardait ce commentaire. Une piste 5.1 est convertie en stéréo à l'encodage.

### Sous-titres

- Le film garde les sous-titres d'origine du DVD, au format image (VobSub), en pistes séparées et non incrustés dans l'image.
- Langues gardées, dans cet ordre et si elles sont disponibles : français, anglais, puis français et anglais pour sourds et malentendants. La liste des langues et la conservation des sous-titres pour sourds et malentendants sont des réglages.
- Aucune de ces pistes n'est activée par défaut.
- Quand le DVD n'a aucune piste dans ces langues, grinrip garde en dernier recours sa première piste dont la langue n'est pas déclarée, nommée « Langue inconnue » (Mean Streets : une seule piste, française en fait, sans langue sur le DVD). Le journal la montre dans les pistes gardées (`und`).
- Les sous-titres de commentaires sont écartés. Quand le DVD propose plusieurs pistes du même type pour une langue (par exemple « Wide Screen » et « Letterbox »), seule la première est gardée.

#### Sous-titres lus sur le DVD

HandBrake, tel que les distributions le fournissent (Debian, Ubuntu, Linux Mint), place mal les sous-titres DVD dans le temps : il est compilé avec le FFmpeg du système, sans le correctif que HandBrake applique à sa propre copie de FFmpeg. Un sous-titre réparti sur plusieurs paquets du DVD (la plupart) perd son horodatage, et HandBrake le place 3 secondes après le précédent : les sous-titres prennent de l'avance, parfois de plusieurs minutes, et le premier est perdu. Constaté sur tous les rips (Star Wars V et VI, Deadpool, Path of the Dragon), présent dans toutes les versions Debian (1.6 à 1.11), signalé à Debian en janvier 2024 sans correction.

Grinrip ne demande donc à HandBrake que la vidéo et l'audio, et lit lui-même les sous-titres sur le DVD :
- après l'encodage du titre, il relit le titre sur le DVD avec libdvdread (la bibliothèque de lecture de HandBrake, qui déchiffre les DVD protégés avec libdvdcss) et en extrait les sous-titres gardés ;
- leur instant dans le film vient de leur horodatage sur le DVD, rapporté au début du film en suivant la liste des cellules du titre (fichier IFO) ; seul le premier angle des passages multi-angles est suivi, comme HandBrake ;
- les sous-titres vides (un point affiché 0,03 seconde au début de chaque cellule) sont écartés ; pour une piste de sous-titres forcés tirée d'une piste complète, seules les images marquées « forcées » sont gardées ;
- chaque piste est écrite au format VobSub (`.idx` et `.sub`), avec la palette du DVD, puis ajoutée au film par `mkvmerge` (paquet `mkvtoolnix`), avec son nom, sa langue et ses attributs (par défaut, forcée) ;
- les images des sous-titres sont celles du DVD, octet pour octet, comme celles que HandBrake recopiait ;
- cette relecture prend environ 15 minutes pour un film (7,7 Go à 9 Mo/s) ; elle a lieu après l'encodage, pour ne pas faire lire le lecteur à deux endroits à la fois.

#### Sous-titres forcés

Quand un personnage parle une autre langue que celle de la piste audio, le DVD affiche automatiquement la traduction, même si les sous-titres sont désactivés : ce sont les sous-titres forcés. Ils se présentent sous quatre formes :
- incrustés dans l'image : ils font partie de la vidéo et sont donc conservés d'office ;
- dans la piste de sous-titres complète de la langue audio, sous forme d'images marquées « forcées », que le lecteur DVD affiche seules ;
- dans une piste dédiée, presque vide et marquée « forcée » dans son ensemble, que l'analyse du DVD repère (constaté sur Star Wars VI : pistes « English Forced » et « Francais Forced », chacune en version « Wide Screen » et « Letterbox ») ;
- dans une piste dédiée, presque vide et non marquée, que le lecteur DVD active avec la piste audio (constaté sur Deadpool : une seconde série de pistes en anglais, français, allemand et italien).

**Piste marquée.** Quand le DVD a une piste marquée « forcée » dans la langue, grinrip la prend telle quelle, entière (ses images ne sont pas marquées une à une : n'en garder que les images forcées la viderait), et ne lance pas de recherche pour cette langue. Sur Star Wars VI, la recherche de HandBrake retenait en français la piste complète, pour une seule image marquée « forcée », au lieu de la piste dédiée (27 images).

**Recherche.** Les deux autres formes ne se repèrent pas à l'analyse du DVD. Pour les langues sans piste marquée, grinrip lance donc avant l'encodage la recherche de HandBrake (« Foreign Audio Search ») :
- HandBrake lit toutes les pistes de sous-titres de la langue cherchée et retient soit des images marquées « forcées », soit une piste utilisée 10 % du temps ou moins.
- HandBrake ne cherche que dans la langue de la première piste audio. Grinrip fait donc une recherche par langue audio gardée, en plaçant chaque fois cette langue en première piste, et arrête HandBrake dès la recherche terminée, avant tout encodage.
- La piste retenue est notée dans le journal de grinrip.
- Si la piste dédiée retenue est celle que grinrip avait prise comme piste complète de la langue (la première de cette langue), la piste complète devient une autre piste normale de la langue, au même format (« Wide Screen », « Letterbox »…) ; sans autre piste, seule la piste des forcés est gardée. Sur Le Sel de la Terre, la piste 1 ne traduit que les passages en portugais : sans cette règle, le film avait deux fois cette piste et pas la piste 2.
- Chaque recherche relit le film en entier : il faut compter une douzaine de minutes de plus par langue.
- Les presets de HandBrake lancent d'eux-mêmes cette recherche, pour la VO seulement, et ajoutent la piste trouvée sans nom, activée par défaut, en plus de celles demandées. Grinrip désactive cette recherche automatique : il exporte le preset, la désactive dans la copie exportée et réimporte cette copie à chaque appel de HandBrakeCLI. Les presets enregistrés de HandBrake ne sont pas modifiés.

**Résultat dans le film :**
- Pour chaque langue audio gardée, une piste de sous-titres forcés est ajoutée, nommée par exemple « Coréen (forcés) ». Elle contient la piste marquée du DVD, ou, selon ce qu'a trouvé HandBrake, soit les images marquées « forcées » de la piste complète, soit la piste dédiée entière.
- Si la recherche ne trouve rien pour une langue, il n'y a pas de piste « (forcés) » pour cette langue : elle serait vide.
- La piste « (forcés) » de la VO est la seule piste de sous-titres activée par défaut. Elle s'affiche donc d'elle-même avec la piste audio par défaut, uniquement pendant les passages concernés.
- Les sous-titres forcés ne sont pas incrustés dans l'image : ceux de la VO s'afficheraient aussi pendant l'écoute en français. Avec l'audio en français, il faut choisir la piste « Français (forcés) » dans le lecteur.
- Les pistes « (forcés) » peuvent être désactivées par un réglage.

**Limite connue :** HandBrake peut se tromper de piste s'il en existe une peu remplie qui n'est pas une piste de forcés (sous-titres de bonus mal étiquetés, par exemple). Elle s'afficherait alors d'office pendant le film. Les sous-titres de commentaires, plus remplis, n'ont pas été retenus à tort sur Star Wars V (ils couvrent 15 % du film).

## Copie vers un disque réseau

Le film peut être copié sur un disque réseau (NAS, serveur) après l'encodage. La copie s'active dans la section `[transfer]` du fichier de configuration (`enabled = yes`). Le fichier local est toujours conservé.

### Réglages

- `host` : le serveur, sous la forme `utilisateur@serveur`, ou un nom déclaré dans `~/.ssh/config` (par exemple `myserver`, avec son adresse, son utilisateur et sa clé).
- `port` : le port SSH du serveur, facultatif. S'il est vide, c'est celui que `~/.ssh/config` déclare pour ce serveur, sinon 22. S'il est renseigné, il est transmis à toutes les commandes (`-o Port=…`) et à l'adresse ouverte dans Thunar.
- `remote_path` : le dossier de destination, tel que le voit le compte utilisé. Pour un compte enfermé dans un dossier (« chroot »), c'est le chemin vu depuis ce dossier.
- `method` : la commande de copie, parmi celles fournies par le système (aucune bibliothèque Python supplémentaire) :
  - `sftp` (recommandée) convient aussi aux comptes limités au SFTP, sans shell. Le film est envoyé sous le nom `NOM.mkv.part`, puis renommé une fois complet : un fichier incomplet ne porte jamais le nom final.
  - `rsync` demande un shell sur le serveur. Il écrit dans un fichier temporaire caché, renommé à la fin.
  - `scp` écrit directement sous le nom final : une copie interrompue laisse un fichier tronqué.

### Authentification

L'authentification se fait uniquement par clé SSH : grinrip tourne sans terminal et ne peut pas saisir de mot de passe. Les commandes sont lancées en mode non interactif (`BatchMode=yes`) : sans clé valide, la copie échoue aussitôt au lieu d'attendre une saisie. Il faut donc :
1. créer une clé SSH sans phrase de passe, réservée à cet usage ;
2. l'installer sur le serveur (avec `ssh-copy-id`, ou à la main dans le fichier `authorized_keys` du compte si celui-ci n'accepte que le SFTP) ;
3. vérifier que `sftp serveur` se connecte sans rien demander, et que le compte peut écrire dans le dossier de destination.

### Déroulement

- **Pas de vérification préalable.** Le disque réseau n'est pas vérifié avant le rip : un disque injoignable (serveur éteint, clé SSH refusée) n'empêche jamais de ripper le DVD. Si la copie échoue à la fin, un message en donne la cause, indique où le film est gardé sur le disque local, et son bouton « Modifier la configuration » ouvre l'éditeur (pour corriger `host`, `port`, `remote_path`, ou désactiver la copie). Jusqu'au 20 décembre 2026, grinrip vérifiait le dossier avant la question et refusait de ripper s'il était injoignable.
- **Moment de la copie.** Les fichiers sont copiés un par un, après l'encodage de tous les titres et l'éjection du DVD.
- **Progression.** Une fenêtre « Copie vers *serveur* » indique l'avancement de chaque fichier. Comme ces commandes n'affichent leur progression que dans un terminal, l'avancement est lu dans `/proc/PID/fdinfo` : c'est la position de lecture du fichier local par la commande de copie.
- **Annulation.** La copie peut être annulée depuis cette fenêtre.
- **Échec.** En cas d'échec ou d'annulation, un message indique la cause, l'emplacement du fichier local et le journal à consulter (`transfer.log`). Les fichiers suivants ne sont pas copiés.
- **Fichier existant.** Un fichier du même nom déjà présent sur le serveur est remplacé.

## Éditeur de configuration

Une fenêtre GTK permet de modifier `~/.grinrip_config` sans éditeur de texte.

- **Ouverture.** On l'ouvre depuis le menu des applications (« Grinrip – Configuration », avec l'icône de grinrip), par la commande `grinrip.py config`, ou par le bouton « Modifier la configuration » des messages d'erreur liés à la configuration (configuration invalide, copie vers le disque réseau échouée). Ce bouton lance l'éditeur dans un processus détaché : il reste ouvert une fois grinrip terminé.
- **Présentation.** Un onglet par section du fichier : Général, Encodage, Audio, Sous-titres, TMDb, Copie réseau. Chaque réglage a un champ adapté (dossier, nombre, liste, interrupteur…) et son explication. Un dernier onglet, « À propos », donne la version de grinrip et la mention de TMDb exigée par ses conditions d'utilisation : son logo et la phrase « This program uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB. », avec sa traduction.
- **Enregistrement.** Seules les lignes des réglages modifiés changent : les commentaires et les ajouts faits à la main sont conservés. Une copie de sauvegarde (`.bak`) est faite avant. Une valeur invalide est signalée et rien n'est enregistré.
- **Disques de Thunar.** Dans l'onglet Copie réseau, un sélecteur propose les disques SFTP montés ou en favori dans Thunar (adresses `sftp://` ou `ssh://`, lues dans les montages GVFS et dans `~/.config/gtk-3.0/bookmarks`). En choisir un remplit le serveur, le port et le dossier, active la copie et choisit la méthode `sftp`. Le dossier reste à compléter si besoin.
- **Tests.** Des boutons « Tester » vérifient la clé TMDb et l'accès au disque réseau avec les valeurs saisies, avant même de les enregistrer.

## Historique des besoins

Deux besoins ont été ajoutés après la première version, et sont réalisés :
- la copie du film sur un disque réseau (voir « Copie vers un disque réseau ») ;
- un éditeur graphique de la configuration (voir « Éditeur de configuration »).
