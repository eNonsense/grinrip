"""Lecture et écriture des réglages Xfce avec la commande xfconf-query."""

import subprocess
from collections.abc import Callable

# Exécute une commande et renvoie (code de sortie, sortie standard).
Runner = Callable[[list[str]], tuple[int, str]]


def run_command(args: list[str]) -> tuple[int, str]:
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    return result.returncode, result.stdout


class XfconfError(Exception):
    """Échec d'écriture d'un réglage Xfce."""


class Xfconf:
    """Accès aux propriétés xfconf ; les valeurs sont manipulées sous forme de texte."""

    def __init__(self, run: Runner = run_command) -> None:
        self._run = run

    def get(self, channel: str, prop: str) -> str | None:
        """Renvoie la valeur de la propriété, ou None si elle n'existe pas."""
        code, output = self._run(["xfconf-query", "-c", channel, "-p", prop])
        return output.rstrip("\n") if code == 0 else None

    def set(self, channel: str, prop: str, value_type: str, value: str) -> None:
        """Écrit la propriété (en la créant si besoin) ; value_type : bool, string…"""
        args = ["xfconf-query", "-c", channel, "-p", prop, "-n", "-t", value_type, "-s", value]
        self._check(args, f"impossible d'écrire {channel} {prop}")

    def reset(self, channel: str, prop: str) -> None:
        """Supprime la propriété (retour au comportement par défaut d'Xfce)."""
        self._check(["xfconf-query", "-c", channel, "-p", prop, "-r"], f"impossible de supprimer {channel} {prop}")

    def _check(self, args: list[str], message: str) -> None:
        code, _ = self._run(args)
        if code != 0:
            raise XfconfError(message)
