"""Does the desktop start grinrip itself for an inserted video DVD? (docs/detection-behaviour.md)

Nemo (Cinnamon, LMDE) and Caja (MATE) show their own window when a video DVD
is inserted: "Rip with grinrip" is in its list of applications (desktop entry
RIP_ENTRY_ID, written by desktop.py). GNOME Shell offers the same choice when
its automatic start is enabled (off by default). The three read the same
settings, in a schema of their own: no automatic start at all
(`autorun-never`), or for each content type, start the default application
(`autorun-x-content-start-app`), do nothing (`-ignore`) or open the folder
(`-open-folder`); a type in none of the lists gets the window.

Grinrip's first aim is to work without the user: insert a DVD, walk away,
the film is ripped. So the user service still asks its question, with its
countdown, when the desktop shows its window: without anybody at the screen,
the rip starts at the end of the countdown; "Rip with grinrip" chosen in the
window meanwhile starts nothing more (one rip at a time). The service only
holds back when the desktop starts grinrip itself ("Always do this" with
grinrip), so that there is one question, the one of that grinrip.

No external call here: the settings are read by autorun_settings.py.
"""

from dataclasses import dataclass

VIDEO_DVD = "x-content/video-dvd"
RIP_ENTRY_ID = "grinrip-rip.desktop"

# Schema of the settings, by name of desktop in XDG_CURRENT_DESKTOP.
SCHEMAS = {
    "X-Cinnamon": "org.cinnamon.desktop.media-handling",
    "MATE": "org.mate.media-handling",
    "GNOME": "org.gnome.desktop.media-handling",
}


@dataclass(frozen=True)
class AutorunSettings:
    """The automatic start settings of the desktop, and its default application for video DVDs."""

    never: bool
    start_app: tuple[str, ...] = ()
    ignore: tuple[str, ...] = ()
    open_folder: tuple[str, ...] = ()
    default_application: str | None = None  # desktop entry id, for example "grinrip-rip.desktop"


def settings_schema(current_desktop: str) -> str | None:
    """Schema of the desktop named in XDG_CURRENT_DESKTOP ("ubuntu:GNOME"…); None for the others (KDE, Xfce)."""
    for name in current_desktop.split(":"):
        if name in SCHEMAS:
            return SCHEMAS[name]
    return None


def desktop_starts_grinrip(settings: AutorunSettings | None) -> bool:
    """True when the desktop starts grinrip itself for a video DVD (the user service must not)."""
    if settings is None or settings.never:
        return False
    return VIDEO_DVD in settings.start_app and settings.default_application == RIP_ENTRY_ID
