"""Tests des réglages qui dépendent du réseau, lancés depuis l'éditeur de configuration.

Chaque test renvoie un résultat (réussi ou non) et un message destiné à l'utilisateur.
Logique pure : les accès réseau passent par des fonctions remplaçables dans les tests.
"""

import urllib.error
from collections.abc import Callable
from dataclasses import dataclass

from grinrip.config.settings import TransferSettings
from grinrip.delivery.transfer import TransferError, check_remote
from grinrip.tracks.tmdb import Fetcher, best_match, fetch_json, request_headers, search_url

TMDB_TEST_QUERY = "star wars"


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    message: str


def check_tmdb_key(api_key: str, fetch: Fetcher = fetch_json) -> CheckResult:
    """Recherche d'essai sur TMDb : distingue clé absente, refusée, réseau indisponible et clé valide."""
    api_key = api_key.strip()
    if not api_key:
        return CheckResult(False, "Aucune clé : la langue d'origine sera déduite des pistes du DVD.")
    try:
        response = fetch(search_url(TMDB_TEST_QUERY, api_key), request_headers(api_key))
    except urllib.error.HTTPError as error:
        if error.code == 401:
            return CheckResult(False, "Clé refusée par TMDb : vérifiez qu'elle est complète et sans espace.")
        return CheckResult(False, f"TMDb a répondu par une erreur (code {error.code}).")
    except (urllib.error.URLError, OSError) as error:
        reason = getattr(error, "reason", error)
        return CheckResult(False, f"TMDb est injoignable : pas de connexion à Internet ? ({reason})")
    except ValueError:
        return CheckResult(False, "Réponse de TMDb illisible.")
    match = best_match(response, ["en"]) if isinstance(response, dict) else None
    if match is None:
        return CheckResult(False, "Réponse de TMDb inattendue : la recherche d'essai n'a rien trouvé.")
    return CheckResult(True, f"Clé acceptée : la recherche d'essai a trouvé « {match.title} ».")


def check_network_folder(settings: TransferSettings,
                         check: Callable[[TransferSettings], None] = check_remote) -> CheckResult:
    """Même vérification qu'avant un rip : connexion par clé SSH et dossier joignable."""
    if not settings.host or not settings.remote_path:
        return CheckResult(False, "Indiquez le serveur et le dossier sur le serveur.")
    try:
        check(settings)
    except TransferError as error:
        return CheckResult(False, f"Échec : {error}")
    return CheckResult(True, f"Le dossier {settings.host}:{settings.remote_path} est joignable.")
