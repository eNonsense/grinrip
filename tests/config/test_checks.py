"""Tests of the editor's check buttons (config/checks.py), with a simulated network."""

import io
import unittest
import urllib.error

from grinrip.config.checks import check_network_folder, check_tmdb_key
from grinrip.config.settings import TransferSettings
from grinrip.delivery.transfer import TransferError

STAR_WARS = {"results": [{"media_type": "movie", "title": "Star Wars", "original_language": "en"}]}


def answering(response=None, error: Exception | None = None):
    calls = []

    def fetch(url: str, headers: dict[str, str]):
        calls.append((url, headers))
        if error:
            raise error
        return response

    fetch.calls = calls  # type: ignore[attr-defined]
    return fetch


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://api.themoviedb.org", code, "erreur", {}, io.BytesIO())  # type: ignore[arg-type]


class TmdbKeyTest(unittest.TestCase):
    def test_valid_key(self) -> None:
        fetch = answering(STAR_WARS)
        result = check_tmdb_key(" abc123 ", fetch)
        self.assertTrue(result.ok)
        self.assertEqual(result.message, "Clé acceptée : la recherche d'essai a trouvé « Star Wars ».")
        self.assertIn("api_key=abc123", fetch.calls[0][0])

    def test_long_token_goes_in_the_header(self) -> None:
        fetch = answering(STAR_WARS)
        check_tmdb_key("x" * 50, fetch)
        self.assertEqual(fetch.calls[0][1]["Authorization"], "Bearer " + "x" * 50)

    def test_no_key(self) -> None:
        fetch = answering(STAR_WARS)
        result = check_tmdb_key("  ", fetch)
        self.assertFalse(result.ok)
        self.assertIn("déduite des pistes", result.message)
        self.assertEqual(fetch.calls, [])

    def test_refused_key(self) -> None:
        result = check_tmdb_key("faux", answering(error=http_error(401)))
        self.assertFalse(result.ok)
        self.assertIn("Clé refusée", result.message)

    def test_other_http_error(self) -> None:
        self.assertIn("code 503", check_tmdb_key("abc", answering(error=http_error(503))).message)

    def test_no_network(self) -> None:
        result = check_tmdb_key("abc", answering(error=urllib.error.URLError("Name or service not known")))
        self.assertFalse(result.ok)
        self.assertIn("injoignable", result.message)
        self.assertIn("Name or service not known", result.message)

    def test_timeout(self) -> None:
        self.assertIn("injoignable", check_tmdb_key("abc", answering(error=TimeoutError("timed out"))).message)

    def test_unexpected_answer(self) -> None:
        self.assertFalse(check_tmdb_key("abc", answering({"results": []})).ok)
        self.assertFalse(check_tmdb_key("abc", answering(["pas", "un", "objet"])).ok)


class NetworkFolderTest(unittest.TestCase):
    settings = TransferSettings(True, "sftp", "myserver", "/srv/video/grinrip")

    def test_reachable(self) -> None:
        checked = []
        result = check_network_folder(self.settings, checked.append)
        self.assertEqual(checked, [self.settings])
        self.assertTrue(result.ok)
        self.assertEqual(result.message, "Le dossier myserver:/srv/video/grinrip est joignable.")

    def test_unreachable(self) -> None:
        def refuse(settings: TransferSettings) -> None:
            raise TransferError("le dossier myserver:/x est injoignable (No such file or directory).")

        result = check_network_folder(self.settings, refuse)
        self.assertFalse(result.ok)
        self.assertEqual(result.message, "Échec : le dossier myserver:/x est injoignable (No such file or directory).")

    def test_missing_settings(self) -> None:
        result = check_network_folder(TransferSettings(True, "sftp", "", "/films"), lambda s: None)
        self.assertFalse(result.ok)
        self.assertIn("Indiquez le serveur", result.message)


if __name__ == "__main__":
    unittest.main()
