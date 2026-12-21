"""Tests of the TMDb search (tmdb.py), with a fake server."""

import unittest
import urllib.error
import urllib.parse

from grinrip.tracks.tmdb import TmdbMatch, effective_key, find_original_language, search_query

V3_KEY = "0123456789abcdef0123456789abcdef"
BEARER = "eyJhbGciOiJIUzI1NiJ9." + "x" * 60


class FakeTmdb:
    """Answers according to the search; remembers the requests received."""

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
            "EASY_RIDER_DVD_VIDEO": "easy rider",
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
        self.assertEqual(find_original_language("OLD_BOY", V3_KEY, ["fr", "ko"], "fr", tmdb), TmdbMatch("Old Boy", "ko"))
        params, headers = tmdb.requests[0]
        self.assertEqual(params["api_key"], [V3_KEY])
        self.assertNotIn("Authorization", headers)

    def test_remake_departed_by_disc_languages(self) -> None:
        results = {"oldboy": [
            {"media_type": "movie", "title": "Oldboy (2013)", "original_language": "en"},
            {"media_type": "movie", "title": "Old Boy (2003)", "original_language": "ko"},
        ]}
        korean_disc = find_original_language("OLDBOY", V3_KEY, ["fr", "ko"], "fr", FakeTmdb(results))
        self.assertEqual(korean_disc, TmdbMatch("Old Boy (2003)", "ko"))
        american_disc = find_original_language("OLDBOY", V3_KEY, ["fr", "en"], "fr", FakeTmdb(results))
        self.assertEqual(american_disc.original_language, "en")
        unknown_disc = find_original_language("OLDBOY", V3_KEY, ["de"], "fr", FakeTmdb(results))
        self.assertEqual(unknown_disc.original_language, "en")  # none on the disc: the first one

    def test_dubbing_language_counts_last(self) -> None:
        """Real answer of TMDb for "affreux" (Affreux_DVD, Italian and French tracks), shortened."""
        results = {"affreux": [
            {"media_type": "movie", "title": "The Dreadful", "original_language": "fr"},
            {"media_type": "movie", "title": "Affreux, bêtes et très méchants", "original_language": "fr"},
            {"media_type": "movie", "title": "Surviving Christmas", "original_language": "en"},
            {"media_type": "movie", "title": "Ugly, Dirty and Bad", "original_language": "it"},
        ]}
        match = find_original_language("Affreux_DVD", V3_KEY, ["it", "fr"], "fr", FakeTmdb(results))
        self.assertEqual(match, TmdbMatch("Ugly, Dirty and Bad", "it"))
        french_only = find_original_language("Affreux_DVD", V3_KEY, ["fr"], "fr", FakeTmdb(results))
        self.assertEqual(french_only, TmdbMatch("The Dreadful", "fr"))  # French film: the dubbing language is on the disc

    def test_title_in_the_dubbing_language_and_year(self) -> None:
        tmdb = FakeTmdb({"affreux": [
            {"media_type": "movie", "title": "Affreux, sales et méchants", "original_title": "Brutti, sporchi e cattivi",
             "original_language": "it", "release_date": "1976-09-23"},
        ]})
        match = find_original_language("Affreux_DVD", V3_KEY, ["it", "fr"], "fr", tmdb)
        self.assertEqual(match, TmdbMatch("Affreux, sales et méchants", "it", 1976))
        self.assertEqual(tmdb.requests[0][0]["language"], ["fr"])

    def test_series_year_and_unknown_date(self) -> None:
        tmdb = FakeTmdb({"la casa": [
            {"media_type": "tv", "name": "La casa de papel", "original_language": "es", "first_air_date": "2017-05-02"},
            {"media_type": "movie", "title": "La casa", "original_language": "es", "release_date": ""},
        ]})
        first, second = (find_original_language("LA_CASA", V3_KEY, ["es"], "fr", tmdb),
                         find_original_language("LA_CASA", V3_KEY, ["xx"], "fr", tmdb))
        self.assertEqual(first.year, 2017)
        self.assertTrue(first.series)
        self.assertFalse(find_original_language("LA_CASA", V3_KEY, ["xx"], "fr", FakeTmdb({"la casa": [
            {"media_type": "movie", "title": "La casa", "original_language": "es"}]})).series)
        self.assertEqual(second.year, 2017)  # none on the disc: the first one
        undated = FakeTmdb({"la casa": [{"media_type": "movie", "title": "La casa", "original_language": "es"}]})
        self.assertIsNone(find_original_language("LA_CASA", V3_KEY, ["es"], "fr", undated).year)

    def test_series(self) -> None:
        tmdb = FakeTmdb({"la casa de papel": [{"media_type": "tv", "name": "La casa de papel", "original_language": "es"}]})
        self.assertEqual(find_original_language("LA_CASA_DE_PAPEL", V3_KEY, ["es"], "fr", tmdb).original_language, "es")

    def test_retries_without_last_words(self) -> None:
        tmdb = FakeTmdb({"path ofthe": [{"media_type": "tv", "name": "X", "original_language": "en"}]})
        self.assertEqual(find_original_language("PATH_OFTHE_DRAGON_SCN", V3_KEY, ["fr", "en"], "fr", tmdb).original_language, "en")
        self.assertEqual(tmdb.queries(), ["path ofthe dragon scn", "path ofthe dragon", "path ofthe"])

    def test_not_found(self) -> None:
        tmdb = FakeTmdb()
        self.assertIsNone(find_original_language("INCONNU_AU_BATAILLON", V3_KEY, [], "fr", tmdb))
        self.assertEqual(tmdb.queries(), ["inconnu au bataillon", "inconnu au"])

    def test_bearer_token(self) -> None:
        tmdb = FakeTmdb()
        find_original_language("FILM", BEARER, [], "fr", tmdb)
        params, headers = tmdb.requests[0]
        self.assertEqual(headers["Authorization"], f"Bearer {BEARER}")
        self.assertNotIn("api_key", params)

    def test_no_key_no_request(self) -> None:
        tmdb = FakeTmdb()
        self.assertIsNone(find_original_language("FILM", "", [], "fr", tmdb))
        self.assertEqual(tmdb.requests, [])

    def test_errors_never_raise(self) -> None:
        for error in (urllib.error.URLError("pas de réseau"), TimeoutError(), ValueError("JSON illisible")):
            with self.subTest(error=type(error).__name__):
                tmdb = FakeTmdb(error=error)
                self.assertIsNone(find_original_language("FILM", V3_KEY, [], "fr", tmdb))
                self.assertEqual(len(tmdb.requests), 1)  # no new attempt after an error


if __name__ == "__main__":
    unittest.main()


class EffectiveKeyTest(unittest.TestCase):
    def test_personal_key_first(self) -> None:
        self.assertEqual(effective_key(" mine ", "grinrip"), "mine")

    def test_project_key_without_a_personal_one(self) -> None:
        self.assertEqual(effective_key("  ", "grinrip"), "grinrip")
