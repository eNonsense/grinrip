"""Interface graphique de grinrip, entièrement en GTK : question, progression, erreur.

Le scénario du rip ne l'appelle que par GtkInterface (interface UserInterface de services.py)."""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import IO, Protocol

from grinrip.system.desktop import open_config_editor
from grinrip.ui.dialogs import Answer, ErrorChoice, ask_with_countdown, show_error_dialog

TITLE = "Grinrip"
PROGRESS_SCRIPT = Path(__file__).with_name("progress_window.py")
PROGRESS_CANCELLED = 3  # code de sortie de progress_window.py après « Annuler »


def ask_rip(disc_name: str, timeout: int, episodes: int = 1,
            ask: Callable[[str, str, int], Answer] = ask_with_countdown) -> bool:
    """Demande s'il faut ripper le DVD, avec un décompte (et le nombre d'épisodes d'une série).

    Seul un « Non » explicite (ou la fermeture de la fenêtre) refuse : sans
    réponse dans le délai, ou si la fenêtre ne peut pas s'afficher, le rip démarre.
    """
    series = f"\nDVD de série : {episodes} épisodes." if episodes > 1 else ""
    text = f"Un DVD vidéo a été inséré : {disc_name}{series}\n\nVoulez-vous le ripper ?"
    return ask(TITLE, text, timeout) != Answer.NO


EDIT_CONFIG = "Modifier la configuration"


def show_error(message: str, config_path: Path | None = None,
               show: Callable[..., ErrorChoice] = show_error_dialog,
               open_editor: Callable[[Path], None] = open_config_editor) -> None:
    """Message d'erreur ; avec `config_path`, un bouton ouvre l'éditeur de configuration."""
    if config_path is None:
        show(TITLE, message)
    elif show(TITLE, message, EDIT_CONFIG) is ErrorChoice.ACTION:
        open_editor(config_path)


class Process(Protocol):
    stdin: IO[str] | None

    def poll(self) -> int | None: ...
    def terminate(self) -> None: ...
    def wait(self, timeout: float | None = None) -> int: ...


def start_progress_window(args: list[str]) -> Process:
    return subprocess.Popen(args, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)


class ProgressWindow:
    """Fenêtre de progression (processus progress_window.py) ; à utiliser avec « with ».

    Après « Annuler » confirmé, `cancelled` devient vrai : c'est à l'appelant
    d'arrêter le travail en cours. Si la fenêtre ne peut pas s'afficher, le
    travail continue sans elle.
    """

    def __init__(self, text: str, start: Callable[[list[str]], Process] = start_progress_window) -> None:
        self._args = [sys.executable, str(PROGRESS_SCRIPT), TITLE, text]
        self._start = start
        self._process: Process | None = None

    def __enter__(self) -> "ProgressWindow":
        self._process = self._start(self._args)
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @property
    def cancelled(self) -> bool:
        return self._process is not None and self._process.poll() == PROGRESS_CANCELLED

    def update(self, percent: float, text: str | None = None) -> None:
        """Met à jour la barre (0 à 100) et, si donné, le texte affiché (sur une ligne)."""
        if text is not None:
            self._send("# " + " ".join(text.splitlines()))
        self._send(f"{min(100.0, max(0.0, percent)):.1f}")

    def pause_estimate(self, text: str) -> None:
        """Suspend l'estimation du temps restant (étape à la vitesse non représentative)."""
        self._send("~ " + " ".join(text.splitlines()))

    def resume_estimate(self) -> None:
        """Reprend l'estimation du temps restant, calculée à partir de maintenant."""
        self._send("~")

    def close(self) -> None:
        """Ferme l'entrée de la fenêtre, ce qui la ferme ; la force si elle ne répond pas."""
        if self._process is None:
            return
        if self._process.stdin is not None:
            try:
                self._process.stdin.close()
            except BrokenPipeError:
                pass
        try:
            self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._process.terminate()
            self._process.wait(timeout=5)
        self._process = None

    def _send(self, line: str) -> None:
        if self._process is None or self._process.stdin is None or self._process.poll() is not None:
            return
        try:
            self._process.stdin.write(line + "\n")
            self._process.stdin.flush()
        except BrokenPipeError:
            pass  # fenêtre fermée entre-temps


class GtkInterface:
    """Les fenêtres GTK du rip (interface UserInterface de services.py)."""

    def ask_rip(self, disc_name: str, timeout: int, episodes: int) -> bool:
        return ask_rip(disc_name, timeout, episodes)

    def show_error(self, message: str, config_path: Path | None = None) -> None:
        show_error(message, config_path)

    def progress(self, text: str) -> ProgressWindow:
        return ProgressWindow(text)
