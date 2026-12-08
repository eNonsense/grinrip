"""Tests de la recherche TMDb (tmdb.py), avec un faux serveur."""

import unittest
import urllib.error
import urllib.parse

from grinrip.tracks.tmdb import TmdbMatch, find_original_language, search_query

V3_KEY = "0123456789abcdef0123456789abcdef"
BEARER = "eyJhbGciOiJIUzI1NiJ9." + "x" * 60


class FakeTmdb:
    """Répond selon la recherche ; mémorise les requêtes reçues."""

    def __init__(self, answers: dict[str, list[dict]] | None = None, error: Exception | None = None) -> None:
        self.answers = answers or {}
        self.error = error
        self.requests: list[tuple[dict[str, list[str]], dict[str, str]]] = []

    def __call__(self, url: str, headers: dict[str, str]) -> dict:
        params = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.requests.append((params, headers))
        if self.error:
            raise self.error
        return {"results": self.answers.get(params["query"][0], [])}

    def queries(self) -> list[str]:
        return [params["query"][0] for params, _ in self.requests]


class SearchQueryTest(unittest.TestCase):
    def test_cleanup(self) -> None:
        cases = {
            "STAR_WARS_EP4_PAL": "star wars ep4",
            "AMELIE_DISC2": "amelie",
            "LE_GRAND_BLEU_ZONE2_FR": "le grand bleu",
            "Oldboy.2003": "oldboy 2003",
            "THE_OFFICE_S2_D1": "the office",
        }
        for volume, expected in cases.items():
            with self.subTest(volume=volume):
                self.assertEqual(search_query(volume), expected)


class FindOriginalLanguageTest(unittest.TestCase):
    def test_found(self) -> None:
        tmdb = FakeTmdb({"old boy": [
            {"media_type": "person", "name": "Old Boy"},
            {"media_type": "movie", "title": "Old Boy", "original_language": "ko"},
        ]})
        self.assertEqual(find_original_language("OLD_BOY", V3_KEY, ["fr", "ko"], tmdb), TmdbMatch("Old Boy", "ko"))
        params, headers = tmdb.requests[0]
        self.assertEqual(params["api_key"], [V3_KEY])
        self.assertNotIn("Authorization", headers)

    def test_remake_departed_by_disc_languages(self) -> None:
        results = {"oldboy": [
            {"media_type": "movie", "title": "Oldboy (2013)", "original_language": "en"},
            {"media_type": "movie", "title": "Old Boy (2003)", "original_language": "ko"},
        ]}
        korean_disc = find_original_language("OLDBOY", V3_KEY, ["fr", "ko"], FakeTmdb(results))
        self.assertEqual(korean_disc, TmdbMatch("Old Boy (2003)", "ko"))
        american_disc = find_original_language("OLDBOY", V3_KEY, ["fr", "en"], FakeTmdb(results))
        self.assertEqual(american_disc.original_language, "en")
        unknown_disc = find_original_language("OLDBOY", V3_KEY, ["de"], FakeTmdb(results))
        self.assertEqual(unknown_disc.original_language, "en")  # aucun sur le disque : le premier

    def test_series(self) -> None:
        tmdb = FakeTmdb({"la casa de papel": [{"media_type": "tv", "name": "La casa de papel", "original_language": "es"}]})
        self.assertEqual(find_original_language("LA_CASA_DE_PAPEL", V3_KEY, ["es"], tmdb).original_language, "es")

    def test_retries_without_last_words(self) -> None:
        tmdb = FakeTmdb({"path ofthe": [{"media_type": "tv", "name": "X", "original_language": "en"}]})
        self.assertEqual(find_original_language("PATH_OFTHE_DRAGON_SCN", V3_KEY, ["fr", "en"], tmdb).original_language, "en")
        self.assertEqual(tmdb.queries(), ["path ofthe dragon scn", "path ofthe dragon", "path ofthe"])

    def test_not_found(self) -> None:
        tmdb = FakeTmdb()
        self.assertIsNone(find_original_language("INCONNU_AU_BATAILLON", V3_KEY, [], tmdb))
        self.assertEqual(tmdb.queries(), ["inconnu au bataillon", "inconnu au"])

    def test_bearer_token(self) -> None:
        tmdb = FakeTmdb()
        find_original_language("FILM", BEARER, [], tmdb)
        params, headers = tmdb.requests[0]
        self.assertEqual(headers["Authorization"], f"Bearer {BEARER}")
        self.assertNotIn("api_key", params)

    def test_no_key_no_request(self) -> None:
        tmdb = FakeTmdb()
        self.assertIsNone(find_original_language("FILM", "", [], tmdb))
        self.assertEqual(tmdb.requests, [])

    def test_errors_never_raise(self) -> None:
        for error in (urllib.error.URLError("pas de réseau"), TimeoutError(), ValueError("JSON illisible")):
            with self.subTest(error=type(error).__name__):
                tmdb = FakeTmdb(error=error)
                self.assertIsNone(find_original_language("FILM", V3_KEY, [], tmdb))
                self.assertEqual(len(tmdb.requests), 1)  # pas de nouvel essai après une erreur


if __name__ == "__main__":
    unittest.main()
