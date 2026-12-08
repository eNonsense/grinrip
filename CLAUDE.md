# Grinrip

Script de rip automatique de DVD sous Linux Mint (Xfce).

- Brief fonctionnel : [grinrip.md](grinrip.md). C'est la référence ; le mettre à jour si une décision le modifie.
- Plan de réalisation par étapes : [PLAN.md](PLAN.md). Suivre les étapes dans l'ordre ; une étape n'est terminée que lorsque ses tests passent.

## Conventions

- Tout le code source est dans `src/` : point d'entrée `src/grinrip.py`, modules dans le paquet `src/grinrip/`.
- Fichiers courts : un module par responsabilité, environ 150 lignes au maximum. Au-delà, découper.
- Python 3.12, bibliothèque standard uniquement (pas de dépendance pip). Les outils externes (HandBrakeCLI, xfconf-query, eject, rsync, scp) sont appelés avec `subprocess`.
- Seule exception : toute l'interface graphique est en GTK 3 via PyGObject (paquets apt `python3-gi` et `gir1.2-gtk-3.0`, installés par défaut sur Linux Mint). Pas de zenity. Les fenêtres affichées par grinrip lui-même sont dans `dialogs.py` ; la fenêtre de progression tourne dans un processus à part (`progress_window.py`) pour rester réactive pendant l'encodage.
- Code lisible par un humain avant tout : noms explicites, annotations de type, fonctions courtes.
- Identifiants en anglais ; commentaires, messages et boîtes de dialogue en français.
- Tests avec `unittest` dans `tests/`, un fichier `test_<module>.py` par module ; données d'exemple dans `tests/fixtures/`. Lancement : `python3 -m unittest discover -s tests -t .`
- Les modules de logique (config, language, tracks, naming) ne font aucun appel externe, pour être testables sans DVD.
- Ne jamais écraser `~/.grinrip_config` existant : seul l'éditeur de configuration le modifie, sur « Enregistrer », en place (`config_writer.py`, après sauvegarde). Ne jamais lancer `sudo` sans confirmation de l'utilisateur.

## Branches et versions

- `develop` : branche de travail, où se font tous les nouveaux développements.
- `master` : uniquement les versions publiées ; `develop` y est fusionnée à chaque publication, avec une étiquette `vX.Y.Z` (numérotation sémantique, identique à `__version__` dans `src/grinrip/__init__.py`).
- `v0` : preuve de concept figée (étiquette `v0.9.0`), à ne plus modifier sauf correction indispensable.
