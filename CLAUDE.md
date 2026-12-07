# Grinrip

Script de rip automatique de DVD sous Linux Mint (Xfce).

- Brief fonctionnel : [grinrip.md](grinrip.md). C'est la référence ; le mettre à jour si une décision le modifie.
- Plan de réalisation par étapes : [PLAN.md](PLAN.md). Suivre les étapes dans l'ordre ; une étape n'est terminée que lorsque ses tests passent.

## Conventions

- Tout le code source est dans `src/` : point d'entrée `src/grinrip.py`, modules dans le paquet `src/grinrip/`.
- Fichiers courts : un module par responsabilité, environ 150 lignes au maximum. Au-delà, découper.
- Python 3.12, bibliothèque standard uniquement (pas de dépendance pip). Les outils externes (HandBrakeCLI, zenity, xfconf-query, eject, rsync, scp) sont appelés avec `subprocess`.
- Code lisible par un humain avant tout : noms explicites, annotations de type, fonctions courtes.
- Identifiants en anglais ; commentaires, messages et boîtes de dialogue en français.
- Tests avec `unittest` dans `tests/`, un fichier `test_<module>.py` par module ; données d'exemple dans `tests/fixtures/`. Lancement : `python3 -m unittest discover -s tests -t .`
- Les modules de logique (config, language, tracks, naming) ne font aucun appel externe, pour être testables sans DVD.
- Ne jamais écraser `~/.grinrip_config` existant ; ne jamais lancer `sudo` sans confirmation de l'utilisateur.
