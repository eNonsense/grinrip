# Grinrip

Rip automatique de DVD sous Linux. La version 0 (preuve de concept) tourne sur Linux Mint Xfce ; la version 1, en cours, en fait un paquet Debian pour plusieurs distributions et bureaux.

- Brief fonctionnel : [docs/poc-design.md](docs/poc-design.md). C'est la référence ; le mettre à jour si une décision le modifie.
- Brief de la version 1 (paquet Debian, compatibilité, traduction) : [docs/package.md](docs/package.md), en anglais. Même règle : le mettre à jour si une décision le modifie.
- Plan de réalisation par étapes : [PLAN.md](PLAN.md). Suivre les étapes dans l'ordre ; une étape n'est terminée que lorsque ses tests passent.

## Conventions

- Tout le code source est dans `src/` : point d'entrée `src/grinrip.py`, modules dans le paquet `src/grinrip/`, rangés en sous-paquets par domaine : `config`, `disc`, `tracks`, `encoding`, `delivery`, `system`, `ui` (voir l'étape 20 de PLAN.md). `rip.py` (le scénario) et `cli.py` restent à la racine du paquet.
- Fichiers courts : un module par responsabilité, environ 150 lignes au maximum. Au-delà, découper.
- Python 3.12, bibliothèque standard uniquement (pas de dépendance pip). Les outils externes (HandBrakeCLI, xfconf-query, eject, rsync, scp) sont appelés avec `subprocess`.
- Seule exception : toute l'interface graphique est en GTK 3 via PyGObject (paquets apt `python3-gi` et `gir1.2-gtk-3.0`, installés par défaut sur Linux Mint, dépendances du paquet ailleurs). GTK 3 seul : ni GTK 4 ni Qt (voir package.md). Pas de zenity. Toute l'interface est dans le sous-paquet `ui` : les fenêtres affichées par grinrip lui-même sont dans `ui/dialogs.py` ; la fenêtre de progression tourne dans un processus à part (`ui/progress_window.py`) pour rester réactive pendant l'encodage.
- Code lisible par un humain avant tout : noms explicites, annotations de type, fonctions courtes.
- Langues du code :
  - identifiants en anglais ;
  - commentaires, docstrings et messages du journal : en français jusqu'à l'étape 22, qui les passe en anglais ; ensuite, en anglais ;
  - messages de l'application (fenêtres, erreurs, commandes) : en français jusqu'à l'étape 23 ; ensuite, écrits en anglais dans le code, entourés de `_()` et traduits en français avec gettext (`po/fr.po`).
- Langues des documents : poc-design.md, PLAN.md et CLAUDE.md restent en français ; package.md, le README (à partir de l'étape 22) et les manuels sont en anglais. Messages de commit en anglais.
- Tests avec `unittest` dans `tests/`, rangés comme les sources (`tests/<sous-paquet>/test_<module>.py`, un fichier par module) ; données d'exemple dans `tests/fixtures/` (chemin : `from tests import FIXTURES`). Lancement : `python3 -m unittest discover -s tests -t .`
- Outils extérieurs du rip (fenêtres, lecteur, HandBrakeCLI, copie réseau, gestionnaire de fichiers, TMDb, horloge) : le scénario ne les appelle que par les interfaces de `services.py` ; `cli.py` assemble les implémentations réelles, les tests utilisent celles de `tests/fakes.py`. Un nouvel outil extérieur suit le même chemin.
- Les modules de logique (`config/settings.py`, `tracks/language.py`, `tracks/selection.py`, `encoding/naming.py`…) ne font aucun appel externe, pour être testables sans DVD.
- Ne jamais écraser `~/.grinrip_config` existant : seul l'éditeur de configuration le modifie, sur « Enregistrer », en place (`config/writer.py`, après sauvegarde). Ne jamais lancer `sudo` sans confirmation de l'utilisateur.
- La commande `setup` (et `system/install.py`, `system/xfconf.py`, `system/volman.py`) ne sert que jusqu'au paquet Debian (étape 27), qui la remplace : ne plus l'étendre.

## Branches et versions

- `develop` : branche de travail, où se font tous les nouveaux développements.
- `main` : uniquement les versions publiées ; `develop` y est fusionnée à chaque publication, avec une étiquette `vX.Y.Z` (numérotation sémantique, identique à `__version__` dans `src/grinrip/__init__.py`).
- `v0` : preuve de concept figée (étiquette `v0.9.0`), à ne plus modifier sauf correction indispensable.
