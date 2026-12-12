"""Reading of the desktop's automatic start settings (autorun.py), through GSettings and GIO.

Read again at each video DVD: the user may change them, for example with
"Always do this" in the window of Nemo or Caja.
"""

import os

from gi.repository import Gio

from grinrip.system.autorun import VIDEO_DVD, AutorunSettings, desktop_starts_grinrip, settings_schema


class DesktopAutorun:
    """DesktopAutorun interface of services.py."""

    def starts_grinrip(self) -> bool:
        return desktop_starts_grinrip(read_settings(os.environ.get("XDG_CURRENT_DESKTOP", "")))


def read_settings(current_desktop: str) -> AutorunSettings | None:
    """The settings of this desktop; None if it has none, or if its schema is not installed."""
    schema_id = settings_schema(current_desktop)
    source = Gio.SettingsSchemaSource.get_default()
    if schema_id is None or source is None or source.lookup(schema_id, True) is None:
        return None  # Gio.Settings would end the program on a missing schema
    settings = Gio.Settings.new(schema_id)
    default = Gio.AppInfo.get_default_for_type(VIDEO_DVD, False)
    return AutorunSettings(
        never=settings.get_boolean("autorun-never"),
        start_app=tuple(settings.get_strv("autorun-x-content-start-app")),
        ignore=tuple(settings.get_strv("autorun-x-content-ignore")),
        open_folder=tuple(settings.get_strv("autorun-x-content-open-folder")),
        default_application=default.get_id() if default is not None else None,
    )
