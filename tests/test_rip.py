"""Tests du scénario complet (rip.py, encoding/jobs.py, system/logs.py) : DVD, fenêtres, TMDb et HandBrake simulés."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from grinrip import rip
from grinrip.delivery.transfer import TransferError
from grinrip.disc import checked_scan
from grinrip.disc.scan import parse_scan_output
from grinrip.encoding import run_jobs
from grinrip.encoding.encode import EncodeCancelled, EncodeError, EncodeProgress
from grinrip.system.logs import single_instance
from grinrip.tracks.subtitles import ForcedTrack
from tests import FIXTURES

MOUNT = Path("/media/moi/PATH_OFTHE_DRAGON_SCN")


class FakeWindow:
    def __init__(self, text: str) -> None:
        self.updates: list[tuple[float, str | None]] = []
        self.estimate: list[str] = []
        self.cancelled = False

    def __enter__(self) -> "FakeWindow":
        return self

    def __exit__(self, *exc_info: object) -> None:
        pass

    def update(self, percent: float, text: str | None = None) -> None:
        self.updates.append((percent, text))

    def pause_estimate(self, text: str) -> None:
        self.estimate.append("pause")

    def resume_estimate(self) -> None:
        self.estimate.append("reprise")


def option(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


class RipTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.log_dir = tmp / "cache"
        self.config = tmp / "config"
        self.config.write_text(f"[general]\ndestination = {tmp / 'films'}\n", encoding="utf-8")
        self.scan = parse_scan_output((FIXTURES / "scan_path_of_the_dragon.txt").read_text(encoding="utf-8"))
        self.encoded: list[Path] = []
        self.windows: list[FakeWindow] = []
        self.encode_effect: Exception | None = None
        self.progress = [EncodeProgress(50.0)]
        self.searched: list[list[str]] = []
        self.forced_found: ForcedTrack | None = None
        self.patches = {
            "is_video_dvd": mock.patch.object(rip.drive, "is_video_dvd", return_value=True),
            "find_device": mock.patch.object(rip.drive, "find_device", return_value="/dev/sr0"),
            "disc_name": mock.patch.object(rip.drive, "disc_name", return_value="PATH_OFTHE_DRAGON_SCN"),
            "eject": mock.patch.object(rip.drive, "eject", return_value=True),
            "scan_disc": mock.patch.object(checked_scan, "scan_disc", return_value=self.scan),
            "ask_rip": mock.patch.object(rip.interaction, "ask_rip", return_value=True),
            "show_error": mock.patch.object(rip.interaction, "show_error"),
            "window": mock.patch.object(rip.interaction, "ProgressWindow", side_effect=self._window),
            "tmdb": mock.patch.object(rip, "find_original_language", return_value=None),
            "encode_to": mock.patch.object(run_jobs, "encode_to", side_effect=self._encode),
            "copy_file": mock.patch.object(rip.finish, "copy_file"),
            "check_remote": mock.patch.object(rip, "check_remote"),
            "open_folder": mock.patch.object(rip.finish, "start_detached"),
            "preset": mock.patch.object(run_jobs, "prepare_preset", return_value=["--preset", "Fast 1080p30"]),
            "search": mock.patch.object(run_jobs, "search_forced", side_effect=self._search),
        }
        self.mocks = {name: patch.start() for name, patch in self.patches.items()}
        self.addCleanup(mock.patch.stopall)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _window(self, text: str) -> FakeWindow:
        self.windows.append(FakeWindow(text))
        return self.windows[-1]

    def _encode(self, command_for, final_path: Path, on_progress, log_path) -> None:
        command = command_for(final_path.with_name(final_path.name + ".part"))
        self.assertIn("--stop-at", command)  # l'option --extrait est transmise
        if self.encode_effect:
            raise self.encode_effect
        for progress in self.progress:
            on_progress(progress)
        self.encoded.append(final_path)

    def _search(self, command: list[str], output: Path, log_path: Path, on_progress) -> ForcedTrack | None:
        self.searched.append(command)
        on_progress(50.0)
        return self.forced_found

    def run_rip(self) -> int:
        return rip.run_rip(MOUNT, self.config, excerpt_seconds=30, log_dir=self.log_dir, console=False)

    def test_series_dvd_is_fully_ripped_then_ejected(self) -> None:
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.mocks["ask_rip"].assert_called_once_with("PATH_OFTHE_DRAGON_SCN", 30, 2)
        self.assertEqual([p.name for p in self.encoded],
                         ["PATH_OFTHE_DRAGON_SCN_E01.mkv", "PATH_OFTHE_DRAGON_SCN_E02.mkv"])
        # Progression globale : épisode 1 à 50 % → 25 %, épisode 2 à 50 % → 75 %.
        self.assertEqual(self.windows[0].updates[3][1], "PATH_OFTHE_DRAGON_SCN, épisode 2/2 : 50 %")
        self.mocks["eject"].assert_called_once_with("/dev/sr0")
        self.mocks["show_error"].assert_not_called()

    def test_forced_subtitle_search_pauses_the_time_estimate(self) -> None:
        self.run_rip()
        window = self.windows[0]
        # Une seule langue audio (français) : une recherche par épisode, sur la piste audio 1.
        self.assertEqual([option(command, "--audio") for command in self.searched], ["1", "1"])
        self.assertEqual(window.estimate, ["pause", "reprise", "pause", "reprise"])
        self.assertEqual(window.updates[0][1],
                         "PATH_OFTHE_DRAGON_SCN, épisode 1/2 : recherche des sous-titres forcés (français), 50 %")
        # Recherche = 10 % du titre, encodage = 90 % restants ; deux épisodes pour la barre entière.
        self.assertEqual([round(u[0], 2) for u in window.updates], [2.5, 27.5, 52.5, 77.5])
        self.assertEqual(window.updates[1][1], "PATH_OFTHE_DRAGON_SCN, épisode 1/2 : 50 %")

    def test_forced_track_found_by_the_search_is_encoded(self) -> None:
        self.forced_found = ForcedTrack(number=1, flagged_only=False)
        commands: list[list[str]] = []
        original = self.mocks["encode_to"].side_effect

        def encode(command_for, final_path, on_progress, log_path) -> None:
            commands.append(command_for(final_path))
            original(command_for, final_path, on_progress, log_path)

        self.mocks["encode_to"].side_effect = encode
        self.run_rip()
        self.assertEqual(option(commands[0], "--subtitle"), "1,1")
        self.assertEqual(option(commands[0], "--subname"), "Français,Français (forcés)")
        self.assertFalse(any(arg.startswith("--subtitle-forced") for arg in commands[0]))  # piste dédiée entière
        self.assertIn("Sous-titres forcés (fr) : piste 1 du DVD (piste dédiée, gardée entière)",
                      (self.log_dir / "grinrip.log").read_text(encoding="utf-8"))

    def test_no_forced_track_when_the_search_finds_nothing(self) -> None:
        commands: list[list[str]] = []
        original = self.mocks["encode_to"].side_effect
        self.mocks["encode_to"].side_effect = lambda c, f, p, l: commands.append(c(f)) or original(c, f, p, l)
        self.run_rip()
        self.assertNotIn("(forcés)", option(commands[0], "--subname"))

    def test_journal(self) -> None:
        self.run_rip()
        journal = (self.log_dir / "grinrip.log").read_text(encoding="utf-8")
        self.assertIn("titres [1, 2] choisis", journal)
        self.assertIn("TMDb : aucun résultat", journal)
        self.assertIn("VO en, audio [2:en, 1:fr]", journal)
        self.assertIn("DVD éjecté.", journal)

    def test_not_a_video_dvd(self) -> None:
        self.mocks["is_video_dvd"].return_value = False
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.mocks["ask_rip"].assert_not_called()
        self.mocks["eject"].assert_not_called()

    def test_refused_stops_without_ejecting(self) -> None:
        self.mocks["ask_rip"].return_value = False
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)
        self.assertEqual(self.encoded, [])
        self.mocks["tmdb"].assert_not_called()
        self.mocks["eject"].assert_not_called()

    def test_refused_disc_remounted_soon_after_is_not_asked_again(self) -> None:
        self.mocks["ask_rip"].return_value = False
        self.run_rip()
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)  # relancé par le remontage du DVD
        self.mocks["ask_rip"].assert_called_once()
        self.mocks["scan_disc"].assert_called_once()

    def test_disc_vanishing_during_scan_is_silent(self) -> None:
        self.mocks["scan_disc"].side_effect = rip.ScanError("HandBrakeCLI n'a pas pu analyser le DVD (code 2).")
        self.mocks["is_video_dvd"].side_effect = [True, False]  # présent au lancement, parti après l'analyse
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.mocks["show_error"].assert_not_called()
        self.mocks["eject"].assert_not_called()

    def test_disc_vanishing_during_a_successful_scan_is_silent(self) -> None:
        self.mocks["is_video_dvd"].side_effect = [True, False]  # analyse tronquée : résultat ignoré
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.mocks["ask_rip"].assert_not_called()
        self.mocks["show_error"].assert_not_called()
        self.mocks["eject"].assert_not_called()

    def test_scan_failure_on_a_present_disc_is_reported(self) -> None:
        self.mocks["scan_disc"].side_effect = rip.ScanError("HandBrakeCLI n'a pas pu analyser le DVD (code 2).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertIn("code 2", self.mocks["show_error"].call_args[0][0])
        self.mocks["eject"].assert_called_once_with("/dev/sr0")

    def test_cancelled_encoding_stops_without_ejecting(self) -> None:
        self.encode_effect = EncodeCancelled()
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)
        self.mocks["eject"].assert_not_called()
        self.mocks["show_error"].assert_not_called()

    def test_encoding_failure_ejects_and_shows_error(self) -> None:
        self.encode_effect = EncodeError("HandBrakeCLI a échoué (code 3).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.mocks["eject"].assert_called_once_with("/dev/sr0")
        message = self.mocks["show_error"].call_args[0][0]
        self.assertIn("HandBrakeCLI a échoué (code 3).", message)
        self.assertIn("Le DVD a été éjecté.", message)
        self.assertIn("grinrip.log", message)
        self.assertIsNone(self.mocks["show_error"].call_args[0][1])  # rien à corriger dans la configuration

    def test_invalid_config_offers_the_editor(self) -> None:
        self.config.write_text("[general]\ndialog_timeout = vingt\n", encoding="utf-8")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        message, config_path = self.mocks["show_error"].call_args[0]
        self.assertIn("dialog_timeout", message)
        self.assertEqual(config_path, self.config)

    def test_unexpected_error_is_logged(self) -> None:
        self.mocks["scan_disc"].side_effect = RuntimeError("bug")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertIn("Erreur inattendue", self.mocks["show_error"].call_args[0][0])
        self.assertIn("RuntimeError: bug", (self.log_dir / "grinrip.log").read_text(encoding="utf-8"))

    def test_failed_ejection_is_not_announced(self) -> None:
        self.mocks["eject"].return_value = False
        self.encode_effect = EncodeError("échec")
        self.run_rip()
        self.assertNotIn("éjecté", self.mocks["show_error"].call_args[0][0])

    def enable_transfer(self) -> None:
        with self.config.open("a", encoding="utf-8") as config:
            config.write("[transfer]\nenabled = yes\nmethod = sftp\nhost = myserver\nremote_path = /films\n")

    def enable_open_destination(self) -> None:
        text = self.config.read_text(encoding="utf-8")
        self.config.write_text(text.replace("[general]\n", "[general]\nopen_destination = yes\n"), encoding="utf-8")

    def opened_location(self) -> str:
        self.mocks["open_folder"].assert_called_once()
        command = self.mocks["open_folder"].call_args[0][0]
        self.assertEqual(command[0], "thunar")
        return command[1]

    def test_no_copy_when_transfer_is_disabled(self) -> None:
        self.run_rip()
        self.mocks["copy_file"].assert_not_called()
        self.mocks["check_remote"].assert_not_called()

    def test_unreachable_remote_folder_stops_before_the_question(self) -> None:
        self.enable_transfer()
        self.mocks["check_remote"].side_effect = TransferError("le dossier myserver:/films est injoignable (refus).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.mocks["scan_disc"].assert_called_once()  # c'est bien un DVD vidéo, lisible
        self.mocks["ask_rip"].assert_not_called()
        self.mocks["eject"].assert_called_once_with("/dev/sr0")
        message = self.mocks["show_error"].call_args[0][0]
        self.assertTrue(message.startswith("Le DVD n'a pas été rippé : la copie vers le disque réseau est activée, "
                                           "mais le dossier myserver:/films est injoignable (refus)."))
        self.assertIn(f"section [transfer] de {self.config}", message)
        self.assertIn("enabled = no", message)
        self.assertIn("host, port et remote_path", message)
        self.assertEqual(self.mocks["show_error"].call_args[0][1], self.config)  # bouton « Modifier la configuration »

    def test_no_remote_check_for_a_non_video_disc(self) -> None:
        self.enable_transfer()
        self.mocks["is_video_dvd"].return_value = False
        self.run_rip()
        self.mocks["check_remote"].assert_not_called()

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
        self.mocks["copy_file"].side_effect = TransferError("échec")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(self.opened_location(), str(Path(self._tmp.name) / "films"))

    def test_episodes_are_copied_after_ejection(self) -> None:
        self.enable_transfer()
        self.mocks["copy_file"].side_effect = lambda *args: self.mocks["eject"].assert_called_once()
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        copied = [call.args[1].name for call in self.mocks["copy_file"].call_args_list]
        self.assertEqual(copied, ["PATH_OFTHE_DRAGON_SCN_E01.mkv", "PATH_OFTHE_DRAGON_SCN_E02.mkv"])
        self.assertEqual(self.windows[1].updates[-1], (100, "Copie terminée."))
        self.assertIn("Copié vers myserver : PATH_OFTHE_DRAGON_SCN_E02.mkv",
                      (self.log_dir / "grinrip.log").read_text(encoding="utf-8"))

    def test_copy_failure_keeps_the_local_file(self) -> None:
        self.enable_transfer()
        self.mocks["copy_file"].side_effect = TransferError("sftp a échoué (code 1) vers myserver.")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.mocks["eject"].assert_called_once_with("/dev/sr0")
        self.mocks["copy_file"].assert_called_once()  # pas d'autre essai après un échec
        message = self.mocks["show_error"].call_args[0][0]
        self.assertIn("copie vers myserver a échoué : sftp a échoué (code 1)", message)
        self.assertIn("PATH_OFTHE_DRAGON_SCN_E01.mkv", message)
        self.assertIn("transfer.log", message)

    def test_second_rip_while_one_is_running(self) -> None:
        with single_instance(self.log_dir) as alone:
            self.assertTrue(alone)
            self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.mocks["ask_rip"].assert_not_called()


if __name__ == "__main__":
    unittest.main()
