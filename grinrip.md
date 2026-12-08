# Grinrip

Créer un script pour ripper automatiquement des films sur DVD sur un PC Linux Mint.
La configuration système sur laquelle on se base est celle du PC sur lequel tu t'exécutes.

## Scénario fonctionnel

Une session Xfce est ouverte. Le script se lance automatiquement lorsqu'un DVD vidéo est inséré, grâce au gestionnaire de volumes de Xfce (thunar-volman, réglage « Lancer une commande à l'insertion d'un DVD vidéo »), afin de s'exécuter dans la session de l'utilisateur et de pouvoir afficher des boîtes de dialogue.
Vérifier qu'il s'agit d'un DVD vidéo et non d'un CD audio ou d'un disque de données.
S'il s'agit bien d'un DVD vidéo, afficher une boîte de dialogue pour proposer à l'utilisateur de ripper le DVD, avec les boutons « Oui » et « Non ».
La boîte de dialogue affiche un décompte des secondes restantes. S'il n'y a pas de réponse au bout de 30 secondes (durée réglable dans le fichier de configuration), on considère que c'est accepté et le rip démarre.
Si l'utilisateur choisit « Non », le programme s'arrête.
Seul le titre principal du DVD (le film) est rippé ; les bonus et menus sont ignorés. Il est déterminé avec l'option `--main-feature` de HandBrakeCLI, plus fiable que le choix du titre le plus long face aux DVD protégés qui contiennent de faux titres.

Exception, les DVD de série : si le DVD contient au moins deux titres d'au moins 20 minutes (durée réglable dans le fichier de configuration), il s'agit d'épisodes et tous ces titres sont rippés, chacun dans son fichier. Pour ne pas prendre de faux épisodes :
- les titres de même durée (à 2 secondes près) sont considérés comme des doublons, typiques des DVD protégés, et un seul est gardé ;
- les titres de moins de la moitié de la durée du plus long sont ignorés (making-of, bonus).
La boîte de dialogue indique alors le nombre d'épisodes trouvés.
Une fois le rip terminé, le DVD est éjecté.
Étape finale facultative (réglage `open_destination`, activé par défaut) : le dossier des films s'ouvre dans le gestionnaire de fichiers. C'est le dossier du disque réseau si une copie a été demandée et a réussi, sinon le dossier local.
En cas d'échec du rip, le DVD est éjecté et une boîte de dialogue informe l'utilisateur de l'erreur.

## Technique

On utilisera `handbrake-cli` pour le rip du DVD.
Toute l'interface graphique (question, progression, erreurs) est en GTK 3, la bibliothèque graphique d'Xfce, via PyGObject. La fenêtre de progression affiche une estimation du temps restant ; quand HandBrake commence par une recherche des sous-titres forcés (passe rapide, sans encodage), celle-ci ne compte que pour 10 % de la barre et l'estimation n'est calculée qu'à partir du début de l'encodage ; le bouton « Annuler » demande confirmation, puis arrête l'encodage et supprime le fichier en cours. Toutes les fenêtres portent l'icône de Grinrip (`src/grinrip/grinrip.svg`), un DVD au large sourire avec la faux de la Faucheuse derrière lui : dans la barre des tâches, à gauche du titre de la fenêtre, et à la place du « ? » dans la question.

Le script doit être écrit pour être facilement lisible par un humain. On évitera Bash et Perl ; Python semble une bonne option.

## Réglages

- D'une manière générale, en l'absence de choix explicite dans ce document, les options d'encodage par défaut de HandBrake (interface graphique) conviennent.
- Un fichier de configuration modifiable, au format INI, se trouve dans `~/.grinrip_config`. S'il n'existe pas, le script le crée avec les valeurs par défaut.
- Tous les réglages décrits dans cette section doivent être modifiables facilement, autant que possible, dans ce fichier de configuration.
- Un réglage absent du fichier reprend sa valeur par défaut. Un réglage ou une section inconnus (par exemple une faute de frappe) provoquent une erreur avec un message clair, au lieu d'être ignorés.

### Format du fichier et destination

Le fichier vidéo généré sera au format MKV, encodé en H.264, avec un son stéréo.
La résolution est limitée à 1080p et la cadence à 30 fps, sans agrandissement : la résolution et la cadence de la source sont conservées.
La destination par défaut sera `~/Vidéos/grinrip`.
Le fichier est nommé d'après le nom du volume du DVD. Pour un DVD de série, le numéro de l'épisode sur le disque est ajouté (`NOM_DU_VOLUME_E01.mkv`, `NOM_DU_VOLUME_E02.mkv`…). Si un fichier de ce nom existe déjà, on ajoute un numéro (par exemple `NOM_DU_VOLUME-2.mkv`).
On privilégiera la rapidité d'encodage plutôt que le taux de compression (preset « fast »). La vitesse de l'encodeur (`fast`, `veryfast`, `ultrafast`…) est un réglage du fichier de configuration.

### Pistes audio

#### Langue d'origine

Le script détermine la langue d'origine (VO) du film :

1. Il cherche le film dans une base de données en ligne (TMDb) à partir du nom du volume du DVD et en récupère la langue d'origine. La clé API TMDb se règle dans le fichier de configuration. Si la recherche renvoie plusieurs films ou séries (un film et son remake, par exemple), on préfère le premier dont la langue d'origine est présente sur le DVD.
2. Si la recherche échoue (pas de réseau, film introuvable) ou si la langue trouvée n'est pas présente sur le DVD, il la déduit des pistes audio du disque :
   - si une langue autre que le français et l'anglais est présente, c'est la VO (la première dans l'ordre du disque s'il y en a plusieurs) ;
   - sinon, si l'anglais est présent, c'est la VO ;
   - sinon, si le français est présent, c'est la VO ;
   - sinon, la VO est la langue de la première piste du disque.

#### Pistes conservées

- La piste en VO est placée en premier et marquée « par défaut » : c'est elle que le lecteur joue au démarrage.
- La piste en français est placée en second.
- Si la VO est le français, on ne garde que la piste en français.
- S'il n'y a pas de piste en français, on garde la VO et, si elle existe et n'est pas déjà la VO, la piste en anglais en second.
- Le français (langue de doublage) et l'anglais (langue de repli) sont des réglages du fichier de configuration.
- On ne gardera pas les pistes d'audiodescription (pour malvoyants).
- On ne gardera ni les pistes audio de commentaires, ni les pistes Dolby 5.1, sauf si, pour une langue conservée, la piste 5.1 est la seule disponible. Dans ce cas, elle est gardée et convertie en stéréo.

### Sous-titres

Le fichier généré contient les sous-titres d'origine du DVD, au format image (VobSub), en pistes séparées, non incrustés dans l'image.
Les langues conservées, dans l'ordre et si elles sont disponibles, sont : français, anglais, puis français et anglais pour sourds et malentendants.
Aucune de ces pistes n'est activée par défaut.

#### Sous-titres forcés

Quand un personnage parle une autre langue que celle de la piste audio, le DVD affiche automatiquement la traduction, même si les sous-titres sont désactivés : ce sont les sous-titres forcés. Ils existent sous deux formes :
- incrustés dans l'image du film lui-même : ils font partie de la vidéo et sont conservés d'office ;
- stockés dans la piste de sous-titres de la langue audio, sous forme d'images marquées « forcées », que le lecteur DVD affiche seules.

Le fichier produit doit conserver ce fonctionnement :
- pour chaque langue audio conservée, une piste de sous-titres « forcés » ne contenant que ces images est ajoutée (nommée par exemple « Coréen (forcés) ») ;
- la piste « forcés » de la VO est la seule piste de sous-titres activée par défaut : elle s'affiche automatiquement avec la piste audio par défaut, uniquement pendant les passages concernés ;
- les sous-titres forcés ne sont pas incrustés dans l'image : incruster ceux de la VO les afficherait aussi pendant l'écoute en français. Pour l'audio français, il faut choisir la piste « Français (forcés) » dans le lecteur.
- Limite connue : HandBrake crée la piste « forcés » même si le DVD ne contient aucun sous-titre forcé ; elle est alors vide.

## Pour aller plus loin

D'autres besoins à prendre en considération :
- pouvoir copier le fichier généré sur un disque réseau (SFTP) après l'encodage. Cette copie s'active dans le fichier de configuration ; le fichier local est conservé ; l'authentification se fait par clé SSH. La copie utilise les commandes `rsync`, `scp` ou `sftp` du système, sans bibliothèque Python supplémentaire ; `sftp` convient aux comptes limités au SFTP, et un fichier incomplet n'y prend jamais le nom final. La copie a lieu après l'éjection du DVD ; en cas d'échec, un message indique où se trouve le fichier local. Quand la copie est activée, grinrip vérifie que le dossier distant est joignable, après s'être assuré qu'il s'agit d'un DVD vidéo et l'avoir analysé, mais avant la question. Sinon, le DVD n'est pas rippé : il est éjecté et un message explique la cause et les deux solutions, désactiver la copie ou corriger ses paramètres dans le fichier de configuration.
