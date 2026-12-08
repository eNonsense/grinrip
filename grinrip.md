# Grinrip

Créer un script pour ripper automatiquement des films sur DVD sur un PC Linux Mint.
La configuration système sur laquelle on se base est celle du PC sur lequel tu t'exécutes.

## Scénario fonctionnel

Une session Xfce est ouverte. Le script se lance automatiquement lorsqu'un DVD vidéo est inséré, grâce au gestionnaire de volumes de Xfce (thunar-volman, réglage « Lancer une commande à l'insertion d'un DVD vidéo »), afin de s'exécuter dans la session de l'utilisateur et de pouvoir afficher des boîtes de dialogue.
Vérifier qu'il s'agit d'un DVD vidéo et non d'un CD audio ou d'un disque de données.
S'il s'agit bien d'un DVD vidéo, afficher une boîte de dialogue pour proposer à l'utilisateur de ripper le DVD, avec les boutons « Oui » et « Non ».
La boîte de dialogue affiche un décompte des secondes restantes. S'il n'y a pas de réponse au bout de 30 secondes (durée réglable dans le fichier de configuration), on considère que c'est accepté et le rip démarre.
Si l'utilisateur choisit « Non » ou ferme la fenêtre, le programme s'arrête, sans éjecter le DVD. Si la fenêtre ne peut pas s'afficher (pas d'affichage graphique), le rip démarre comme sans réponse.

Certains lecteurs « rechargent » un DVD protégé pendant sa lecture : le système le démonte puis le remonte, et thunar-volman relance grinrip comme pour un nouveau disque (constaté avec le DVD de Deadpool). grinrip le supporte :
- après un « Non », le même DVD remonté dans les 10 minutes n'est pas reproposé ;
- si le DVD n'est plus monté à la fin de l'analyse, le résultat est écarté (il peut être tronqué : un titre de 11 secondes a ainsi été pris pour le film) et grinrip s'arrête sans message ni éjection ; le lancement qui suit le remontage refait l'analyse.
Un seul rip tourne à la fois : un DVD inséré pendant un rip est ignoré.
Seul le titre principal du DVD (le film) est rippé ; les bonus et menus sont ignorés. Il est déterminé avec l'option `--main-feature` de HandBrakeCLI, plus fiable que le choix du titre le plus long face aux DVD protégés qui contiennent de faux titres.

Exception, les DVD de série : si le DVD contient au moins deux titres d'au moins 20 minutes (durée réglable dans le fichier de configuration), il s'agit d'épisodes et tous ces titres sont rippés, chacun dans son fichier. Pour ne pas prendre de faux épisodes :
- les titres de même durée (à 2 secondes près) sont considérés comme des doublons, typiques des DVD protégés, et un seul est gardé ;
- les titres de moins de la moitié de la durée du plus long sont ignorés (making-of, bonus).
La boîte de dialogue indique alors le nombre d'épisodes trouvés.
Une fois le rip terminé, le DVD est éjecté.
Si la copie vers un disque réseau est activée, le film y est ensuite copié (voir « Copie vers un disque réseau »).
Étape finale facultative (réglage `open_destination`, activé par défaut) : le dossier des films s'ouvre dans le gestionnaire de fichiers Thunar. C'est le dossier du disque réseau si une copie a été demandée et a réussi, sinon le dossier local. Thunar est appelé directement, et non par `xdg-open`, qui peut confier les dossiers à un autre programme (sur ce PC, l'analyseur d'espace disque).
En cas d'échec du rip, le DVD est éjecté et une boîte de dialogue informe l'utilisateur de l'erreur et indique le journal à consulter.
Si l'utilisateur annule l'encodage, le programme s'arrête sans éjecter le DVD ni afficher d'erreur.

Le scénario complet est donc : DVD vidéo ? → analyse du DVD → vérification du disque réseau (si la copie est activée) → question → langue d'origine → encodage de chaque titre → éjection → copie vers le disque réseau (si activée) → ouverture du dossier des films (si activée).

## Technique

On utilisera `handbrake-cli` pour le rip du DVD.
Toute l'interface graphique (question, progression, erreurs) est en GTK 3, la bibliothèque graphique d'Xfce, via PyGObject. La fenêtre de progression tourne dans un processus à part, pour rester réactive pendant l'encodage ; les titres d'un DVD de série partagent une seule fenêtre. Elle affiche une estimation du temps restant. Chaque recherche des sous-titres forcés (une par langue audio gardée, avant l'encodage, sans rien encoder) compte pour 10 % de la barre du titre ; l'estimation n'est calculée qu'à partir du début de l'encodage : sinon, elle serait très optimiste. Le bouton « Annuler » demande confirmation, puis arrête l'encodage et supprime le fichier en cours. Toutes les fenêtres portent l'icône de Grinrip (`src/grinrip/grinrip.svg`), un DVD au large sourire avec la faux de la Faucheuse derrière lui : dans la barre des tâches, à gauche du titre de la fenêtre, et à la place du « ? » dans la question.

Le script doit être écrit pour être facilement lisible par un humain. On évitera Bash et Perl ; Python semble une bonne option.

### Installation et commandes

Le script s'appelle `src/grinrip.py` et propose plusieurs commandes :
- `check` vérifie les dépendances et le fichier de configuration, et donne la commande `apt` pour installer ce qui manque ;
- `setup` crée le fichier de configuration s'il n'existe pas, propose d'installer les dépendances manquantes (aucune commande `sudo` n'est lancée sans confirmation), règle thunar-volman, crée le dossier de destination et installe l'entrée de menu « Grinrip – Configuration » avec l'icône (dans `~/.local/share`). L'ancien réglage de thunar-volman est sauvegardé ; `setup --undo` le restaure et retire l'entrée de menu ;
- `config` ouvre la fenêtre de configuration ;
- `rip <point de montage>` est la commande lancée par thunar-volman ; l'option `--extrait SECONDES` n'encode que le début de chaque titre, pour essayer ;
- `scan <point de montage>` affiche les titres et les pistes du DVD et ce qui serait rippé, sans rien encoder (diagnostic).

Toutes acceptent `--config FICHIER` pour utiliser un autre fichier de configuration.
Les dépendances sont : HandBrakeCLI, libdvdcss (paquet `libdvd-pkg`, pour les DVD protégés), PyGObject et GTK 3, `lsblk`, `eject`, `xfconf-query`, thunar-volman, Thunar si `open_destination` est activé, et `sftp`, `scp` ou `rsync` et `ssh` selon la méthode de copie.

### Journal et fichiers temporaires

- Le journal du rip est écrit dans `~/.cache/grinrip/grinrip.log` : DVD, titres choisis, langue d'origine trouvée, pistes gardées, fin de chaque encodage, éjection, copie. La sortie de HandBrakeCLI va dans `handbrake.log`, celle de la copie dans `transfer.log`, dans le même dossier.
- Pendant l'encodage, le film est écrit sous le nom `NOM.mkv.part` et ne prend son nom final qu'une fois terminé ; en cas d'échec ou d'annulation, ce fichier est supprimé.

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
Les langues conservées, dans l'ordre et si elles sont disponibles, sont : français, anglais, puis français et anglais pour sourds et malentendants. La liste des langues et la conservation des sous-titres pour sourds et malentendants sont des réglages du fichier de configuration.
Aucune de ces pistes n'est activée par défaut.
Les sous-titres de commentaires sont écartés. Quand le DVD propose plusieurs pistes du même type pour une langue (par exemple « Wide Screen » et « Letterbox »), seule la première est gardée.

#### Sous-titres forcés

Quand un personnage parle une autre langue que celle de la piste audio, le DVD affiche automatiquement la traduction, même si les sous-titres sont désactivés : ce sont les sous-titres forcés. Ils existent sous deux formes :
- incrustés dans l'image du film lui-même : ils font partie de la vidéo et sont conservés d'office ;
- stockés dans la piste de sous-titres de la langue audio, sous forme d'images marquées « forcées », que le lecteur DVD affiche seules ;
- stockés dans une piste dédiée, presque vide et non marquée, que le lecteur DVD active avec la piste audio (constaté sur Deadpool : une seconde série de pistes anglais, français, allemand, italien).

Pour les trouver, grinrip lance la recherche de HandBrake (« Foreign Audio Search ») avant l'encodage, une fois par langue audio gardée : HandBrake ne cherche que dans la langue de la première piste audio, d'où une passe par langue, arrêtée dès la recherche finie. HandBrake retient soit des images marquées « forcées », soit une piste utilisée 10 % du temps ou moins ; le choix est noté dans le journal de grinrip. La recherche automatique du preset est désactivée (le preset est exporté puis réimporté sans elle) : elle ajoutait une piste sans nom, activée par défaut, en plus de celles demandées. Chaque recherche relit le titre en entier : compter une douzaine de minutes de plus par langue pour un film.

Le fichier produit doit conserver ce fonctionnement :
- pour chaque langue audio conservée, une piste de sous-titres « forcés » est ajoutée (nommée par exemple « Coréen (forcés) ») : les images marquées « forcées » de la piste complète, ou la piste dédiée entière, selon ce qu'a trouvé HandBrake ;
- la piste « forcés » de la VO est la seule piste de sous-titres activée par défaut : elle s'affiche automatiquement avec la piste audio par défaut, uniquement pendant les passages concernés ;
- les sous-titres forcés ne sont pas incrustés dans l'image : incruster ceux de la VO les afficherait aussi pendant l'écoute en français. Pour l'audio français, il faut choisir la piste « Français (forcés) » dans le lecteur.
- Les pistes « forcés » peuvent être désactivées dans le fichier de configuration.
- Si la recherche ne trouve rien pour une langue, il n'y a pas de piste « forcés » pour cette langue (elle serait vide).
- Limite connue : HandBrake peut se tromper de piste, s'il en existe une peu remplie qui n'est pas une piste de forcés (sous-titres d'un bonus mal étiquetés…) ; elle s'afficherait alors d'office. Les sous-titres de commentaire, plus remplis (15 % du film sur Star Wars V), n'ont pas été retenus.

## Copie vers un disque réseau

Le film peut être copié sur un disque réseau (NAS, serveur) après l'encodage. La copie s'active dans la section `[transfer]` du fichier de configuration (`enabled = yes`) ; le fichier local est toujours conservé.

### Réglages

- `host` : le serveur, sous la forme `utilisateur@serveur`, ou un nom déclaré dans `~/.ssh/config` (par exemple `myserver`, avec son adresse, son utilisateur et sa clé).
- `port` : le port SSH du serveur, facultatif. Vide, c'est celui que déclare `~/.ssh/config` pour ce serveur, sinon 22 ; une valeur est transmise à toutes les commandes (`-o Port=…`) et à l'adresse ouverte dans Thunar.
- `remote_path` : le dossier de destination, tel que le voit le compte utilisé. Pour un compte enfermé dans un dossier (« chroot »), c'est le chemin vu depuis ce dossier.
- `method` : la commande utilisée, parmi celles du système, sans bibliothèque Python supplémentaire :
  - `sftp` : convient aux comptes limités au SFTP, sans shell. Le film est envoyé sous le nom `NOM.mkv.part`, puis renommé une fois complet : un fichier incomplet ne porte jamais le nom final. C'est la méthode recommandée.
  - `rsync` : demande un shell sur le serveur ; il écrit dans un fichier temporaire caché, renommé à la fin.
  - `scp` : écrit directement sous le nom final ; une copie interrompue laisse un fichier tronqué.

### Authentification

L'authentification se fait uniquement par clé SSH : grinrip tourne sans terminal et ne peut pas saisir de mot de passe. Les commandes sont lancées en mode non interactif (`BatchMode=yes`) : sans clé valide, la copie échoue aussitôt au lieu d'attendre une saisie. Il faut donc :
1. créer une clé SSH sans phrase de passe, réservée à cet usage ;
2. l'installer sur le serveur (`ssh-copy-id`, ou à la main dans le fichier `authorized_keys` du compte si celui-ci n'accepte que le SFTP) ;
3. vérifier que `sftp serveur` se connecte sans rien demander, et que le compte peut écrire dans le dossier de destination.

### Déroulement

- Vérification préalable : quand la copie est activée, grinrip vérifie que le dossier distant est joignable (avec `sftp`, en entrant dans le dossier ; avec `ssh test -d` pour `rsync`). Elle a lieu après s'être assuré qu'il s'agit d'un DVD vidéo et l'avoir analysé, mais avant la question, pour ne pas lancer un long encodage dont la copie échouerait. Si le dossier est injoignable, le DVD n'est pas rippé : il est éjecté et un message donne la cause (par exemple « No route to host » ou « No such file or directory ») et les deux solutions : désactiver la copie (`enabled = no`) ou corriger `host` et `remote_path`, dans le fichier de configuration dont le chemin est indiqué.
- La copie a lieu après l'encodage de tous les titres et l'éjection du DVD, titre après titre.
- Une fenêtre de progression « Copie vers serveur » indique l'avancement de chaque fichier. Ces commandes n'affichant leur progression que dans un terminal, l'avancement est lu dans `/proc/PID/fdinfo` : c'est la position de lecture du fichier local par la commande de copie.
- La copie peut être annulée depuis cette fenêtre.
- En cas d'échec ou d'annulation, un message indique la cause, l'emplacement du fichier local et le journal à consulter (`transfer.log`) ; les fichiers suivants ne sont pas copiés.
- Si un fichier du même nom existe déjà sur le serveur, il est remplacé.

## Pour aller plus loin

D'autres besoins à prendre en considération :
- copier le fichier généré sur un disque réseau : fait, voir « Copie vers un disque réseau » ;
- créer un frontend pour éditer la configuration : voir « Frontend de configuration ».

## Frontend de configuration

Une fenêtre GTK permet de modifier `~/.grinrip_config` sans éditeur de texte.
- On l'ouvre depuis le menu des applications (« Grinrip – Configuration », avec l'icône Grinrip), par la commande `grinrip.py config`, ou par un bouton « Modifier la configuration » dans les messages d'erreur liés à la configuration (configuration invalide, disque réseau injoignable). Ce bouton lance l'éditeur dans un processus détaché : il reste ouvert une fois grinrip terminé.
- Un onglet par section du fichier : Général, Encodage, Audio, Sous-titres, TMDb, Copie réseau. Chaque réglage a un champ adapté (dossier, nombre, liste, interrupteur…) et son explication.
- L'enregistrement ne modifie que les lignes des réglages changés : les commentaires et les ajouts faits à la main sont conservés. Une copie de sauvegarde est faite avant. Une valeur invalide est signalée et rien n'est enregistré.
- Onglet Copie réseau : un sélecteur propose les disques SFTP montés ou en favori dans Thunar (adresses `sftp://` ou `ssh://`, lues dans les montages GVFS et dans `~/.config/gtk-3.0/bookmarks`). En choisir un préremplit le serveur, le port et le dossier, active la copie et choisit la méthode `sftp` ; le dossier reste à compléter si besoin.
- Des boutons « Tester » vérifient la clé TMDb et l'accès au disque réseau avec les valeurs saisies, avant même de les enregistrer.
