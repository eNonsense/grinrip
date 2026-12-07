"""Boîtes de dialogue zenity : question de départ, progression, erreur."""

import html
import subprocess
from collections.abc import Callable
from typing import IO, Protocol

TITLE = "Grinrip"
WIDTH = "420"

# Codes de sortie de zenity.
ZENITY_OK = 0
ZENITY_CANCEL = 1
ZENITY_TIMEOUT = 5

# Exécute une commande et renvoie son code de sortie.
Runner = Callable[[list[str]], int]


def run_quietly(args: list[str]) -> int:
    """Lance zenity sans afficher ses avertissements GTK dans le terminal."""
    return subprocess.run(args, stderr=subprocess.DEVNULL, check=False).returncode


def ask_rip(disc_name: str, timeout: int, episodes: int = 1, run: Runner = run_quietly) -> bool:
    """Demande s'il faut ripper le DVD (en précisant le nombre d'épisodes d'un DVD de série).

    Seul un « Non » explicite (ou la fermeture de la fenêtre) refuse : sans
    réponse dans le délai, ou si la fenêtre ne peut pas s'afficher, le rip démarre.
    """
    series = f"DVD de série : {episodes} épisodes.\n" if episodes > 1 else ""
    text = (
        f"Un DVD vidéo a été inséré : {disc_name}\n{series}\n"
        "Voulez-vous le ripper ?\n"
        f"Sans réponse, le rip démarre dans {timeout} secondes."
    )
    code = run([
        "zenity", "--question", "--title", TITLE, "--width", WIDTH, "--no-markup",
        "--text", text, "--ok-label", "Oui", "--cancel-label", "Non", "--timeout", str(timeout),
    ])
    return code != ZENITY_CANCEL


def show_error(message: str, run: Runner = run_quietly) -> None:
    run(["zenity", "--error", "--title", TITLE, "--width", WIDTH, "--no-markup", "--text", message])


class Process(Protocol):
    stdin: IO[str] | None

    def poll(self) -> int | None: ...
    def terminate(self) -> None: ...
    def wait(self, timeout: float | None = None) -> int: ...


def start_zenity_progress(args: list[str]) -> Process:
    return subprocess.Popen(args, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)


class ProgressWindow:
    """Fenêtre de progression ; à utiliser avec « with ».

    Le bouton « Annuler » ferme la fenêtre : `cancelled` devient alors vrai, et
    c'est à l'appelant d'arrêter le travail en cours.
    """

    def __init__(self, text: str, start: Callable[[list[str]], Process] = start_zenity_progress) -> None:
        self._args = [
            "zenity", "--progress", "--title", TITLE, "--width", WIDTH,
            "--text", html.escape(text, quote=False), "--percentage", "0", "--time-remaining",
        ]
        self._start = start
        self._process: Process | None = None

    def __enter__(self) -> "ProgressWindow":
        self._process = self._start(self._args)
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @property
    def cancelled(self) -> bool:
        return self._process is not None and self._process.poll() is not None

    def update(self, percent: float, text: str | None = None) -> None:
        """Met à jour la barre (0 à 100) et, si donné, le texte affiché."""
        if text is not None:
            # Les lignes « # » sont affichées brutes par zenity (contrairement à --text) :
            # pas d'échappement, mais une seule ligne.
            self._send("# " + " ".join(text.splitlines()))
        # Plafond à 99 : à 100 %, zenity active son bouton « Valider », qui fermerait la fenêtre.
        self._send(str(min(99, max(0, int(percent)))))

    def close(self) -> None:
        if self._process is None:
            return
        if self._process.poll() is None:
            self._process.terminate()
        self._process.wait(timeout=5)
        self._process = None

    def _send(self, line: str) -> None:
        if self._process is None or self._process.stdin is None or self.cancelled:
            return
        try:
            self._process.stdin.write(line + "\n")
            self._process.stdin.flush()
        except BrokenPipeError:
            pass  # fenêtre fermée entre-temps : `cancelled` le signalera
