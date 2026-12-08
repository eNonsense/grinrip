"""Contenu par défaut de ~/.grinrip_config.

Ce texte est l'unique source des valeurs par défaut : il est écrit tel quel
à la création du fichier, et relu avant le fichier de l'utilisateur.
"""

DEFAULT_CONFIG_TEXT = """\
# Configuration de grinrip.
# Les lignes commençant par # sont des commentaires.
# Un réglage supprimé reprend sa valeur par défaut.
# Langues : codes à deux lettres (fr, en, es, ko…).

[general]
# Dossier où sont enregistrés les films rippés.
destination = ~/Vidéos/grinrip
# Délai (en secondes) de la question « Ripper ce DVD ? », avec décompte affiché.
# Sans réponse dans ce délai, le rip démarre.
dialog_timeout = 30
# DVD de série : à partir de deux titres de cette durée (en minutes),
# chacun est rippé comme un épisode. Sinon, seul le film principal est rippé.
episode_min_minutes = 20
# Ouvrir le dossier des films dans le gestionnaire de fichiers à la fin du rip
# (yes / no) : le dossier du disque réseau si la copie est activée et a réussi.
open_destination = yes

[encoding]
# Preset HandBrake utilisé pour l'encodage.
preset = Fast 1080p30
# Vitesse de l'encodeur x264 : ultrafast, superfast, veryfast, faster, fast,
# medium, slow… Plus c'est rapide, plus le fichier est gros à qualité égale.
encoder_preset = fast

[audio]
# La piste en langue d'origine (VO) est toujours gardée, en premier.
# Langue de doublage ajoutée en second (aucune si c'est déjà la VO).
dub_language = fr
# Langue ajoutée en second si le DVD n'a pas de piste en langue de doublage.
fallback_language = en

[subtitles]
# Langues de sous-titres gardées, dans l'ordre, séparées par des virgules.
languages = fr, en
# Garder aussi les sous-titres pour sourds et malentendants de ces langues.
hearing_impaired = yes
# Sous-titres forcés : traduction affichée d'office quand un personnage parle une
# autre langue que celle de la piste audio. Une piste « forcés » est ajoutée pour
# chaque langue audio ; celle de la VO s'affiche automatiquement.
forced = yes

[tmdb]
# Clé API TMDb (https://www.themoviedb.org/settings/api) pour trouver
# la langue d'origine du film. Vide : la langue est déduite des pistes du DVD.
api_key =

[transfer]
# Copie du film vers un disque réseau après l'encodage (yes / no).
enabled = no
# Commande utilisée : rsync, scp ou sftp. L'authentification se fait par clé SSH.
# sftp convient aux comptes limités au SFTP, où rsync est refusé.
method = rsync
# Serveur, sous la forme utilisateur@serveur, ou nom d'hôte déclaré dans ~/.ssh/config.
host =
# Port SSH du serveur. Vide : celui de ~/.ssh/config, sinon 22.
port =
# Dossier de destination sur le serveur.
remote_path =
"""
