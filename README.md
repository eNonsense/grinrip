# Grinrip

Rip automatique de DVD vidéo sous Linux Mint (Xfce), avec HandBrakeCLI.

Insérez un DVD : grinrip propose de le ripper, encode le film en MKV avec les bonnes pistes audio et de sous-titres, éjecte le disque, puis copie le fichier sur un disque réseau si vous l'avez demandé.

## Fonctionnement

1. **Insertion du DVD.** Le gestionnaire de volumes de Xfce (thunar-volman) lance grinrip. Un CD audio ou un disque de données est ignoré.
2. **Question.** Une fenêtre demande « Voulez-vous le ripper ? », avec un décompte. Sans réponse au bout de 30 secondes, le rip démarre ; « Non » arrête tout.
3. **Choix des titres.** Seul le film principal est rippé. Un DVD de série (au moins deux titres de 20 minutes ou plus) est rippé en entier, un fichier par épisode.
4. **Langue d'origine.** Elle est cherchée sur TMDb d'après le nom du DVD, ou déduite des pistes du disque sans clé TMDb.
5. **Pistes gardées.**
   - Audio : la version originale en premier (piste par défaut), puis la langue de doublage (français par défaut). L'audiodescription est exclue.
   - Sous-titres : les langues choisies, les sous-titres pour sourds et malentendants, et une piste « forcés » par langue audio. Celle de la VO s'affiche d'office pour les passages en langue étrangère.
6. **Encodage.** Une fenêtre affiche la progression et le temps restant ; « Annuler » arrête l'encodage et supprime le fichier en cours. Le fichier s'appelle `NOM_DU_DVD.mkv`, ou `NOM_DU_DVD_E01.mkv`, `_E02`… pour une série.
7. **Fin.** Le DVD est éjecté, puis le film est copié sur le disque réseau si la copie est activée. Le fichier local est toujours conservé. Le dossier des films s'ouvre ensuite dans Thunar (réglage `open_destination`) : celui du disque réseau après une copie réussie, sinon le dossier local.

Quand la copie est activée, grinrip vérifie, une fois le DVD vidéo reconnu et analysé, que le dossier du disque réseau est joignable. Sinon, il s'arrête avant la question, éjecte le DVD et explique comment désactiver la copie ou corriger ses paramètres.

En cas d'erreur, le DVD est éjecté et une fenêtre indique la cause et le journal à consulter : `~/.cache/grinrip/grinrip.log`.

## Installation

Prérequis : Linux Mint avec Xfce et Python 3.12. Aucun paquet pip n'est nécessaire.

```bash
python3 src/grinrip.py check   # vérifie les dépendances et donne la commande apt pour celles qui manquent
python3 src/grinrip.py setup   # installe ce qui manque, règle thunar-volman, crée ~/.grinrip_config et l'entrée de menu
```

`setup` demande confirmation avant toute commande `sudo` et garde l'ancien réglage de thunar-volman. Pour le restaurer et retirer l'entrée de menu :

```bash
python3 src/grinrip.py setup --undo
```

Les dépendances : `handbrake-cli`, `libdvd-pkg` (lecture des DVD protégés), `python3-gi` et `gir1.2-gtk-3.0` (fenêtres GTK), `eject`, `xfconf`, `thunar-volman`, et `openssh-client` ou `rsync` si la copie réseau est activée.

## Commandes

| Commande | Rôle |
|---|---|
| `grinrip.py check` | Vérifier les dépendances et la configuration. |
| `grinrip.py config` | Modifier la configuration dans une fenêtre. |
| `grinrip.py setup [--undo]` | Installer, ou désinstaller (entrée de menu, ancien réglage de thunar-volman). |
| `grinrip.py rip <point de montage>` | Ripper le DVD monté (c'est ce que lance thunar-volman). |
| `grinrip.py rip <point de montage> --extrait 60` | N'encoder que les 60 premières secondes de chaque titre, pour essayer. |
| `grinrip.py scan <point de montage>` | Afficher les titres et les pistes du DVD, sans rien encoder. |

Toutes acceptent `--config FICHIER` pour utiliser un autre fichier que `~/.grinrip_config`.

## Configuration

La configuration se modifie dans la fenêtre « Grinrip – Configuration » : menu des applications (Paramètres), commande `grinrip.py config`, ou bouton « Modifier la configuration » d'un message d'erreur de configuration. Seules les lignes modifiées changent dans le fichier, après une copie de sauvegarde `.bak`.

Le fichier `~/.grinrip_config` (format INI) est créé par `setup` avec ses valeurs par défaut et des commentaires. Il n'est jamais écrasé. Un réglage supprimé reprend sa valeur par défaut ; un réglage inconnu, par exemple une faute de frappe, provoque une erreur claire.

| Section | Réglage | Défaut | Rôle |
|---|---|---|---|
| `[general]` | `destination` | `~/Vidéos/grinrip` | Dossier des films rippés. |
| | `dialog_timeout` | `30` | Délai de la question, en secondes. |
| | `episode_min_minutes` | `20` | Durée minimale d'un épisode de série. |
| | `open_destination` | `yes` | Ouvrir le dossier des films dans Thunar à la fin. |
| `[encoding]` | `preset` | `Fast 1080p30` | Preset HandBrake. |
| | `encoder_preset` | `fast` | Vitesse de x264 : `veryfast` va plus vite mais donne un fichier plus gros. |
| `[audio]` | `dub_language` | `fr` | Langue de doublage ajoutée après la VO. |
| | `fallback_language` | `en` | Langue ajoutée si le DVD n'a pas la langue de doublage. |
| `[subtitles]` | `languages` | `fr, en` | Langues de sous-titres gardées, dans l'ordre. |
| | `hearing_impaired` | `yes` | Garder les sous-titres pour sourds et malentendants. |
| | `forced` | `yes` | Ajouter les pistes de sous-titres forcés. |
| `[tmdb]` | `api_key` | vide | Clé API TMDb pour trouver la langue d'origine. |
| `[transfer]` | `enabled` | `no` | Copier les films sur un disque réseau. |
| | `method` | `rsync` | `rsync`, `scp` ou `sftp`. |
| | `host` | vide | Serveur : `utilisateur@serveur` ou nom déclaré dans `~/.ssh/config`. |
| | `port` | vide | Port SSH ; vide : celui de `~/.ssh/config`, sinon 22. |
| | `remote_path` | vide | Dossier de destination sur le serveur. |

### Copie vers un disque réseau

La copie se fait par clé SSH, sans mot de passe : grinrip tourne sans terminal et ne peut pas en saisir. Créez une clé sans phrase de passe, installez-la sur le serveur, puis vérifiez que `sftp nom_du_serveur` se connecte sans rien demander.

Dans l'éditeur de configuration, l'onglet Copie réseau propose les disques SFTP montés ou en favori dans Thunar pour préremplir ces réglages.

Choisissez `method = sftp` si le compte du serveur n'accepte que le SFTP. C'est aussi la méthode la plus sûre : le film est envoyé sous un nom provisoire `.part`, puis renommé une fois complet.

```ini
[transfer]
enabled = yes
method = sftp
host = nas
remote_path = /films
```

## Développement

Le code est dans `src/` (point d'entrée `src/grinrip.py`, modules dans `src/grinrip/`). Pour lancer les tests :

```bash
python3 -m unittest discover -s tests -t .
```

Pour aller plus loin : [docs/poc-design.md](docs/poc-design.md) décrit le comportement attendu en détail, [PLAN.md](PLAN.md) les étapes de réalisation, et [CLAUDE.md](CLAUDE.md) les conventions de code.
