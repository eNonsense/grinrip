"""grinrip's own TMDb key, used when the configuration gives none.

Like other large free projects (Kodi, Jellyfin), grinrip ships an application
key, so that the film search works without any step from the user. A personal
key in the configuration ([tmdb] api_key) takes its place: it is the fallback
if this key is ever refused or revoked by TMDb.
Empty: no application key yet, a personal key is needed.
"""

PROJECT_API_KEY = ""
