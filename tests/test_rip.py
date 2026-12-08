"""Tests du scénario complet (rip.py, encoding/jobs.py, system/logs.py).

Le lecteur, HandBrake, les fenêtres, TMDb, la copie et le gestionnaire de fichiers
sont des implémentations factices (tests/fakes.py), transmises par `services`.
"""

import tempfile
import unittest
from pathlib import Path

from grinrip import rip
from grinrip.delivery.transfer import TransferError
from grinrip.disc.scan import ScanError, parse_scan_output
from grinrip.encoding.encode import EncodeCancelled, EncodeError
from grinrip.services import Services
from grinrip.system.logs import single_instance
from grinrip.tracks.subtitles import ForcedTrack
from tests import FIXTURES
from tests.fakes import (FakeClock, FakeDrive, FakeFileManager, FakeHandBrake, FakeMovieDatabase,
                         FakeNetworkCopy, FakeUi)

MOUNT = Path("/media/moi/PATH_OFTHE_DRAGON_SCN")


def option(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


class RipTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.log_dir = tmp / "cache"
        self.config = tmp / "config"
        self.config.write_text(f"[general]\ndestination = {tmp / 'films'}\n", encoding="utf-8")
        scan = parse_scan_output((FIXTURES / "scan_path_of_the_dragon.txt").read_text(encoding="utf-8"))
        self.ui = FakeUi()
        self.drive = FakeDrive("PATH_OFTHE_DRAGON_SCN")
        self.handbrake = FakeHandBrake(scan)
        self.network_copy = FakeNetworkCopy()
        self.file_manager = FakeFileManager()
        self.movie_database = FakeMovieDatabase()
        self.clock = FakeClock()
        self.services = Services(ui=self.ui, drive=self.drive, handbrake=self.handbrake,
                                 network_copy=self.network_copy, file_manager=self.file_manager,
                                 movie_database=self.movie_database, clock=self.clock)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_rip(self) -> int:
        return rip.run_rip(MOUNT, self.config, self.services, excerpt_seconds=30, log_dir=self.log_dir,
                           console=False)

    def error_message(self) -> str:
        self.assertEqual(len(self.ui.errors), 1)
        return self.ui.errors[0][0]

    def journal(self) -> str:
        return (self.log_dir / "grinrip.log").read_text(encoding="utf-8")

    def test_series_dvd_is_fully_ripped_then_ejected(self) -> None:
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.ui.questions, [("PATH_OFTHE_DRAGON_SCN", 30, 2)])
        self.assertEqual([p.name for p in self.handbrake.encoded],
                         ["PATH_OFTHE_DRAGON_SCN_E01.mkv", "PATH_OFTHE_DRAGON_SCN_E02.mkv"])
        # Progression globale : épisode 1 à 50 % → 25 %, épisode 2 à 50 % → 75 %.
        self.assertEqual(self.ui.windows[0].updates[3][1], "PATH_OFTHE_DRAGON_SCN, épisode 2/2 : 50 %")
        self.assertEqual(self.drive.ejected, ["/dev/sr0"])
        self.assertEqual(self.ui.errors, [])

    def test_excerpt_is_passed_to_handbrake(self) -> None:
        self.run_rip()
        self.assertEqual(option(self.handbrake.commands[0], "--stop-at"), "seconds:30")

    def test_forced_subtitle_search_pauses_the_time_estimate(self) -> None:
        self.run_rip()
        window = self.ui.windows[0]
        # Une seule langue audio (français) : une recherche par épisode, sur la piste audio 1.
        self.assertEqual([option(command, "--audio") for command in self.handbrake.searches], ["1", "1"])
        self.assertEqual(window.estimate, ["pause", "reprise", "pause", "reprise"])
        self.assertEqual(window.updates[0][1],
                         "PATH_OFTHE_DRAGON_SCN, épisode 1/2 : recherche des sous-titres forcés (français), 50 %")
        # Recherche = 10 % du titre, encodage = 90 % restants ; deux épisodes pour la barre entière.
        self.assertEqual([round(u[0], 2) for u in window.updates], [2.5, 27.5, 52.5, 77.5])
        self.assertEqual(window.updates[1][1], "PATH_OFTHE_DRAGON_SCN, épisode 1/2 : 50 %")

    def test_forced_track_found_by_the_search_is_encoded(self) -> None:
        self.handbrake.forced_found = ForcedTrack(number=1, flagged_only=False)
        self.run_rip()
        command = self.handbrake.commands[0]
        self.assertEqual(option(command, "--subtitle"), "1,1")
        self.assertEqual(option(command, "--subname"), "Français,Français (forcés)")
        self.assertFalse(any(arg.startswith("--subtitle-forced") for arg in command))  # piste dédiée entière
        self.assertIn("Sous-titres forcés (fr) : piste 1 du DVD (piste dédiée, gardée entière)", self.journal())

    def test_no_forced_track_when_the_search_finds_nothing(self) -> None:
        self.run_rip()
        self.assertNotIn("(forcés)", option(self.handbrake.commands[0], "--subname"))

    def test_journal(self) -> None:
        self.run_rip()
        journal = self.journal()
        self.assertIn("titres [1, 2] choisis", journal)
        self.assertIn("TMDb : aucun résultat", journal)
        self.assertIn("VO en, audio [2:en, 1:fr]", journal)
        self.assertIn("DVD éjecté.", journal)

    def test_not_a_video_dvd(self) -> None:
        self.drive.video_dvd = False
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.ui.questions, [])
        self.assertEqual(self.drive.ejected, [])

    def test_refused_stops_without_ejecting(self) -> None:
        self.ui.answer = False
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)
        self.assertEqual(self.handbrake.encoded, [])
        self.assertEqual(self.movie_database.searches, [])
        self.assertEqual(self.drive.ejected, [])

    def test_refused_disc_remounted_soon_after_is_not_asked_again(self) -> None:
        self.ui.answer = False
        self.run_rip()
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)  # relancé par le remontage du DVD
        self.assertEqual(len(self.ui.questions), 1)
        self.assertEqual(self.handbrake.scans, 1)

    def test_refused_disc_is_asked_again_later(self) -> None:
        self.ui.answer = False
        self.run_rip()
        self.clock.now += 3600  # une heure plus tard
        self.run_rip()
        self.assertEqual(len(self.ui.questions), 2)

    def test_disc_vanishing_during_scan_is_silent(self) -> None:
        self.handbrake.scan_error = ScanError("HandBrakeCLI n'a pas pu analyser le DVD (code 2).")
        self.drive.presence = [True, False]  # présent au lancement, parti après l'analyse
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.ui.errors, [])
        self.assertEqual(self.drive.ejected, [])

    def test_disc_vanishing_during_a_successful_scan_is_silent(self) -> None:
        self.drive.presence = [True, False]  # analyse tronquée : résultat ignoré
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.ui.questions, [])
        self.assertEqual(self.ui.errors, [])
        self.assertEqual(self.drive.ejected, [])

    def test_scan_failure_on_a_present_disc_is_reported(self) -> None:
        self.handbrake.scan_error = ScanError("HandBrakeCLI n'a pas pu analyser le DVD (code 2).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertIn("code 2", self.error_message())
        self.assertEqual(self.drive.ejected, ["/dev/sr0"])

    def test_cancelled_encoding_stops_without_ejecting(self) -> None:
        self.handbrake.encode_error = EncodeCancelled()
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)
        self.assertEqual(self.drive.ejected, [])
        self.assertEqual(self.ui.errors, [])

    def test_encoding_failure_ejects_and_shows_error(self) -> None:
        self.handbrake.encode_error = EncodeError("HandBrakeCLI a échoué (code 3).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(self.drive.ejected, ["/dev/sr0"])
        message = self.error_message()
        self.assertIn("HandBrakeCLI a échoué (code 3).", message)
        self.assertIn("Le DVD a été éjecté.", message)
        self.assertIn("grinrip.log", message)
        self.assertIsNone(self.ui.errors[0][1])  # rien à corriger dans la configuration

    def test_invalid_config_offers_the_editor(self) -> None:
        self.config.write_text("[general]\ndialog_timeout = vingt\n", encoding="utf-8")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertIn("dialog_timeout", self.error_message())
        self.assertEqual(self.ui.errors[0][1], self.config)

    def test_unexpected_error_is_logged(self) -> None:
        self.handbrake.scan_error = RuntimeError("bug")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertIn("Erreur inattendue", self.error_message())
        self.assertIn("RuntimeError: bug", self.journal())

    def test_failed_ejection_is_not_announced(self) -> None:
        self.drive.eject_works = False
        self.handbrake.encode_error = EncodeError("échec")
        self.run_rip()
        self.assertNotIn("éjecté", self.error_message())

    def enable_transfer(self) -> None:
        with self.config.open("a", encoding="utf-8") as config:
            config.write("[transfer]\nenabled = yes\nmethod = sftp\nhost = myserver\nremote_path = /films\n")

    def enable_open_destination(self) -> None:
        text = self.config.read_text(encoding="utf-8")
        self.config.write_text(text.replace("[general]\n", "[general]\nopen_destination = yes\n"), encoding="utf-8")

    def opened_location(self) -> str:
        self.assertEqual(len(self.file_manager.opened), 1)
        return self.file_manager.opened[0]

    def test_no_copy_when_transfer_is_disabled(self) -> None:
        self.run_rip()
        self.assertEqual(self.network_copy.copied, [])
        self.assertEqual(self.network_copy.checks, 0)

    def test_unreachable_remote_folder_stops_before_the_question(self) -> None:
        self.enable_transfer()
        self.network_copy.check_error = TransferError("le dossier myserver:/films est injoignable (refus).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(self.handbrake.scans, 1)  # c'est bien un DVD vidéo, lisible
        self.assertEqual(self.ui.questions, [])
        self.assertEqual(self.drive.ejected, ["/dev/sr0"])
        message = self.error_message()
        self.assertTrue(message.startswith("Le DVD n'a pas été rippé : la copie vers le disque réseau est activée, "
                                           "mais le dossier myserver:/films est injoignable (refus)."))
        self.assertIn(f"section [transfer] de {self.config}", message)
        self.assertIn("enabled = no", message)
        self.assertIn("host, port et remote_path", message)
        self.assertEqual(self.ui.errors[0][1], self.config)  # bouton « Modifier la configuration »

    def test_no_remote_check_for_a_non_video_disc(self) -> None:
        self.enable_transfer()
        self.drive.video_dvd = False
        self.run_rip()
        self.assertEqual(self.network_copy.checks, 0)

    def test_opens_local_folder_without_transfer(self) -> None:
        self.enable_open_destination()
        self.run_rip()
        self.assertEqual(self.opened_location(), str(Path(self._tmp.name) / "films"))

    def test_opens_remote_folder_after_copy(self) -> None:
        self.enable_open_destination()
        self.enable_transfer()
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.opened_location(), "sftp://myserver/films")

    def test_opens_local_folder_when_copy_failed(self) -> None:
        self.enable_open_destination()
        self.enable_transfer()
        self.network_copy.copy_error = TransferError("échec")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(self.opened_location(), str(Path(self._tmp.name) / "films"))

    def test_file_manager_failure_is_not_fatal(self) -> None:
        self.enable_open_destination()
        self.file_manager.error = FileNotFoundError("thunar")
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertIn("Ouverture du dossier", self.journal())

    def test_episodes_are_copied_after_ejection(self) -> None:
        self.enable_transfer()
        self.network_copy.before_copy = lambda: self.assertEqual(self.drive.ejected, ["/dev/sr0"])
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual([path.name for path in self.network_copy.copied],
                         ["PATH_OFTHE_DRAGON_SCN_E01.mkv", "PATH_OFTHE_DRAGON_SCN_E02.mkv"])
        self.assertEqual(self.ui.windows[1].updates[-1], (100, "Copie terminée."))
        self.assertIn("Copié vers myserver : PATH_OFTHE_DRAGON_SCN_E02.mkv", self.journal())

    def test_copy_failure_keeps_the_local_file(self) -> None:
        self.enable_transfer()
        self.network_copy.copy_error = TransferError("sftp a échoué (code 1) vers myserver.")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(self.drive.ejected, ["/dev/sr0"])
        self.assertEqual(len(self.network_copy.copied), 1)  # pas d'autre essai après un échec
        message = self.error_message()
        self.assertIn("copie vers myserver a échoué : sftp a échoué (code 1)", message)
        self.assertIn("PATH_OFTHE_DRAGON_SCN_E01.mkv", message)
        self.assertIn("transfer.log", message)

    def test_second_rip_while_one_is_running(self) -> None:
        with single_instance(self.log_dir) as alone:
            self.assertTrue(alone)
            self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.ui.questions, [])


if __name__ == "__main__":
    unittest.main()
