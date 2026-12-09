"""Checks of the settings that depend on the network, run from the configuration editor.

Each check returns a result (passed or not) and a message for the user.
Pure logic: network access goes through functions that tests can replace.
"""

import urllib.error
from collections.abc import Callable
from dataclasses import dataclass

from grinrip.config.settings import TransferSettings
from grinrip.delivery.transfer import TransferError, check_remote
from grinrip.i18n import _
from grinrip.tracks.tmdb import Fetcher, best_match, fetch_json, request_headers, search_url

TMDB_TEST_QUERY = "star wars"


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    message: str


def check_tmdb_key(api_key: str, fetch: Fetcher = fetch_json) -> CheckResult:
    """Trial search on TMDb: tells apart a missing key, a refused key, an unavailable network and a valid key."""
    api_key = api_key.strip()
    if not api_key:
        return CheckResult(False, _("No key: the original language will be worked out from the DVD tracks."))
    try:
        response = fetch(search_url(TMDB_TEST_QUERY, api_key), request_headers(api_key))
    except urllib.error.HTTPError as error:
        if error.code == 401:
            return CheckResult(False, _("Key refused by TMDb: check that it is complete and without spaces."))
        return CheckResult(False, _("TMDb answered with an error (code {code}).").format(code=error.code))
    except (urllib.error.URLError, OSError) as error:
        reason = getattr(error, "reason", error)
        return CheckResult(False, _("TMDb cannot be reached: no Internet connection? ({reason})").format(reason=reason))
    except ValueError:
        return CheckResult(False, _("Unreadable answer from TMDb."))
    match = best_match(response, ["en"], "") if isinstance(response, dict) else None
    if match is None:
        return CheckResult(False, _("Unexpected answer from TMDb: the test search found nothing."))
    return CheckResult(True, _("Key accepted: the test search found \"{title}\".").format(title=match.title))


def check_network_folder(settings: TransferSettings,
                         check: Callable[[TransferSettings], None] = check_remote) -> CheckResult:
    """Same check as before a rip: SSH key login and reachable folder."""
    if not settings.host or not settings.remote_path:
        return CheckResult(False, _("Enter the server and the folder on the server."))
    try:
        check(settings)
    except TransferError as error:
        return CheckResult(False, _("Failed: {error}").format(error=error))
    return CheckResult(True, _("The folder {host}:{path} can be reached.").format(
        host=settings.host, path=settings.remote_path))
