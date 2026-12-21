"""Search for a film or a series on TMDb (themoviedb.org): its original language, its title
in the user's language and its year, which name the file (naming.py).

Any error (network, key refused, film not found) gives None: the search
must never interrupt the rip.
"""

import json
import re
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from grinrip.tracks.tmdb_key import PROJECT_API_KEY

API_URL = "https://api.themoviedb.org/3/search/multi"
TIMEOUT_SECONDS = 10
MAX_RESULTS = 10  # beyond that, the results are too far from the search

# Common words in volume names, unrelated to the title of the film.
NOISE_WORDS = {
    "dvd", "video", "disc", "disque", "pal", "ntsc", "ws", "fs", "se", "ce",
    "r1", "r2", "r4", "zone1", "zone2", "fr", "uk", "us", "eu", "fra", "eng",
}
NOISE_PATTERN = re.compile(r"^(d|disc|cd|dvd|s|season|saison|vol)\d+$")

# Sends an HTTP request (URL, headers) and returns the decoded JSON response.
Fetcher = Callable[[str, dict[str, str]], Any]


@dataclass(frozen=True)
class TmdbMatch:
    title: str  # in the dubbing language when TMDb has a translation
    original_language: str  # two-letter code
    year: int | None = None  # of release, or of the first broadcast of a series
    series: bool = False  # TMDb "tv": a series; otherwise a film


def fetch_json(url: str, headers: dict[str, str]) -> Any:
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.load(response)


def effective_key(personal_key: str, project_key: str = PROJECT_API_KEY) -> str:
    """The personal key of the configuration if there is one, otherwise grinrip's own key."""
    return personal_key.strip() or project_key


def search_query(volume_name: str) -> str:
    """Turn a volume name ("STAR_WARS_EP4_PAL") into a search query ("star wars ep4")."""
    words = re.split(r"[\s_.\-]+", volume_name.lower())
    return " ".join(w for w in words if w and w not in NOISE_WORDS and not NOISE_PATTERN.match(w))


def find_original_language(
    volume_name: str, api_key: str, disc_languages: list[str], dub_language: str, fetch: Fetcher = fetch_json
) -> TmdbMatch | None:
    """Search for the film or series; when there is no result, remove the last word and try again.

    Among the results, the one whose original language is on the disc is
    preferred: it tells a film from its remakes (Oldboy 2003, Korean, and 2013, American).
    The dubbing language counts last: nearly every disc sold in the country has it,
    so it says nothing of the film ("affreux": "Les Affreux", French, comes before
    "Brutti, sporchi e cattivi", Italian, on the disc with French and Italian tracks).
    """
    if not api_key:
        return None
    words = search_query(volume_name).split()
    while words:
        try:
            response = fetch(search_url(" ".join(words), api_key, dub_language), request_headers(api_key))
            match = best_match(response, disc_languages, dub_language)
        except Exception:  # network, key refused, unreadable response: give up
            return None
        if match:
            return match
        if len(words) <= 2:
            return None
        words.pop()
    return None


def search_url(query: str, api_key: str, language: str = "") -> str:
    """`language`: two-letter code of the titles wanted ("fr"); TMDb gives the original title without a translation."""
    params = {"query": query, "include_adult": "false"}
    if language:
        params["language"] = language
    if not _is_bearer_token(api_key):
        params["api_key"] = api_key
    return f"{API_URL}?{urllib.parse.urlencode(params)}"


def request_headers(api_key: str) -> dict[str, str]:
    """TMDb provides a short key (v3) and a long token ("read access token"): both are accepted."""
    headers = {"Accept": "application/json"}
    if _is_bearer_token(api_key):
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _is_bearer_token(api_key: str) -> bool:
    return len(api_key) > 40


def best_match(response: Any, disc_languages: list[str], dub_language: str) -> TmdbMatch | None:
    """First film or series whose original language is on the disc, other than the dubbing language;
    otherwise, in the dubbing language if it is on the disc; otherwise, the first film or series."""
    matches = [
        TmdbMatch(title=r.get("title") or r.get("name") or "", original_language=r["original_language"].lower(),
                  year=_year(r.get("release_date") or r.get("first_air_date") or ""), series=r.get("media_type") == "tv")
        for r in response.get("results", [])[:MAX_RESULTS]
        if r.get("media_type") in ("movie", "tv") and r.get("original_language")
    ]
    on_disc = [m for m in matches if m.original_language in disc_languages]
    not_dubbed = [m for m in on_disc if m.original_language != dub_language]
    return (not_dubbed or on_disc or matches or [None])[0]


def _year(date: str) -> int | None:
    """"1976-09-23" → 1976; TMDb leaves the date empty when it does not know it."""
    return int(date[:4]) if re.match(r"\d{4}", date) else None


class Tmdb:
    """The real TMDb, over the Internet (MovieDatabase interface of services.py)."""

    def find_original_language(self, disc_name: str, api_key: str, disc_languages: list[str],
                               dub_language: str) -> TmdbMatch | None:
        return find_original_language(disc_name, api_key, disc_languages, dub_language)
