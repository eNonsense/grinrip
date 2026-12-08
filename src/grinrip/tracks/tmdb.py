"""Recherche de la langue d'origine d'un film ou d'une série sur TMDb (themoviedb.org).

Toute erreur (réseau, clé refusée, film introuvable) donne None : la recherche
ne doit jamais interrompre le rip.
"""

import json
import re
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

API_URL = "https://api.themoviedb.org/3/search/multi"
TIMEOUT_SECONDS = 10
MAX_RESULTS = 10  # au-delà, les résultats sont trop éloignés de la recherche

# Mots fréquents dans les noms de volume, sans rapport avec le titre du film.
NOISE_WORDS = {
    "dvd", "disc", "disque", "pal", "ntsc", "ws", "fs", "se", "ce",
    "r1", "r2", "r4", "zone1", "zone2", "fr", "uk", "us", "eu", "fra", "eng",
}
NOISE_PATTERN = re.compile(r"^(d|disc|cd|dvd|s|season|saison|vol)\d+$")

# Envoie une requête HTTP (URL, en-têtes) et renvoie la réponse JSON décodée.
Fetcher = Callable[[str, dict[str, str]], Any]


@dataclass(frozen=True)
class TmdbMatch:
    title: str
    original_language: str  # code à deux lettres


def fetch_json(url: str, headers: dict[str, str]) -> Any:
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.load(response)


def search_query(volume_name: str) -> str:
    """Transforme un nom de volume (« STAR_WARS_EP4_PAL ») en recherche (« star wars ep4 »)."""
    words = re.split(r"[\s_.\-]+", volume_name.lower())
    return " ".join(w for w in words if w and w not in NOISE_WORDS and not NOISE_PATTERN.match(w))


def find_original_language(
    volume_name: str, api_key: str, disc_languages: list[str], fetch: Fetcher = fetch_json
) -> TmdbMatch | None:
    """Cherche le film ou la série ; en l'absence de résultat, retire le dernier mot et recommence.

    Parmi les résultats, celui dont la langue d'origine est présente sur le disque
    est préféré : il départage un film et ses remakes (Oldboy 2003, coréen, et 2013, américain).
    """
    if not api_key:
        return None
    words = search_query(volume_name).split()
    while words:
        try:
            match = best_match(fetch(search_url(" ".join(words), api_key), request_headers(api_key)), disc_languages)
        except Exception:  # réseau, clé refusée, réponse illisible : on renonce
            return None
        if match:
            return match
        if len(words) <= 2:
            return None
        words.pop()
    return None


def search_url(query: str, api_key: str) -> str:
    params = {"query": query, "include_adult": "false"}
    if not _is_bearer_token(api_key):
        params["api_key"] = api_key
    return f"{API_URL}?{urllib.parse.urlencode(params)}"


def request_headers(api_key: str) -> dict[str, str]:
    """TMDb fournit une clé courte (v3) et un jeton long (« jeton d'accès en lecture ») : les deux sont acceptés."""
    headers = {"Accept": "application/json"}
    if _is_bearer_token(api_key):
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _is_bearer_token(api_key: str) -> bool:
    return len(api_key) > 40


def best_match(response: Any, disc_languages: list[str]) -> TmdbMatch | None:
    """Premier film ou série dont la VO est sur le disque ; à défaut, le premier film ou série."""
    matches = [
        TmdbMatch(title=r.get("title") or r.get("name") or "", original_language=r["original_language"].lower())
        for r in response.get("results", [])[:MAX_RESULTS]
        if r.get("media_type") in ("movie", "tv") and r.get("original_language")
    ]
    on_disc = [m for m in matches if m.original_language in disc_languages]
    return (on_disc or matches or [None])[0]


class Tmdb:
    """TMDb réel, par Internet (interface MovieDatabase de services.py)."""

    def find_original_language(self, disc_name: str, api_key: str,
                               disc_languages: list[str]) -> TmdbMatch | None:
        return find_original_language(disc_name, api_key, disc_languages)
