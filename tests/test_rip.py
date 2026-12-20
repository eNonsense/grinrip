"""Tests of the complete scenario (rip.py, encoding/jobs.py, system/logs.py).

The drive, HandBrake, the windows, TMDb, the copy and the file manager are fake
implementations (tests/fakes.py), passed through `services`.
"""

import tempfile
import unittest
from pathlib import Path

from grinrip import rip
from grinrip.delivery.transfer import TransferError
from grinrip.disc.scan import ScanError, parse_scan_output
from grinrip.disc.vob_subtitles import SubtitleUnit
from grinrip.encoding.encode import EncodeCancelled, EncodeError
from grinrip.services import Services
from grinrip.system.logs import single_instance
from grinrip.tracks.subtitles import ForcedTrack
from grinrip.tracks.tmdb import TmdbMatch
from tests import FIXTURES
from tests.fakes import (FakeClock, FakeDrive, FakeDvdReader, FakeFileManager, FakeHandBrake, FakeMovieDatabase,
                         FakeMuxer, FakeNetworkCopy, FakeUi, subtitle_unit)

MOUNT = Path("/media/moi/PATH_OFTHE_DRAGON_SCN")


def option(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


def track_names(mux_command: list[str]) -> list[str]:
    """Names of the subtitle tracks added by mkvmerge."""
    return [mux_command[i + 1].removeprefix("0:") for i, arg in enumerate(mux_command) if arg == "--track-name"]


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
        self.dvd = FakeDvdReader()
        self.muxer = FakeMuxer()
        self.network_copy = FakeNetworkCopy()
        self.file_manager = FakeFileManager()
        self.movie_database = FakeMovieDatabase()
        self.clock = FakeClock()
        self.services = Services(ui=self.ui, drive=self.drive, handbrake=self.handbrake, dvd=self.dvd,
                                 muxer=self.muxer, network_copy=self.network_copy, file_manager=self.file_manager,
                                 movie_database=self.movie_database, clock=self.clock)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_rip(self, from_desktop: bool = False) -> int:
        return rip.run_rip(MOUNT, self.config, self.services, excerpt_seconds=30, log_dir=self.log_dir,
                           console=False, from_desktop=from_desktop)

    def error_message(self) -> str:
        self.assertEqual(len(self.ui.errors), 1)
        return self.ui.errors[0][0]

    def journal(self) -> str:
        return (self.log_dir / "grinrip.log").read_text(encoding="utf-8")

    def test_series_dvd_is_fully_ripped_then_ejected(self) -> None:
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        # Without a TMDb match, the proposed name is the volume name.
        self.assertEqual(self.ui.questions, [("PATH_OFTHE_DRAGON_SCN", "PATH_OFTHE_DRAGON_SCN", 30, 2)])
        films = Path(self._tmp.name) / "films"
        self.assertEqual(sorted(p.name for p in films.iterdir()),
                         ["PATH_OFTHE_DRAGON_SCN - E01.mkv", "PATH_OFTHE_DRAGON_SCN - E02.mkv"])  # no work file left
        self.assertEqual([p.name for p in self.handbrake.encoded],
                         [".PATH_OFTHE_DRAGON_SCN - E01.video.mkv", ".PATH_OFTHE_DRAGON_SCN - E02.video.mkv"])
        self.assertEqual([option(c, "--output") for c in self.muxer.commands],
                         [str(films / "PATH_OFTHE_DRAGON_SCN - E01.mkv.part"), str(films / "PATH_OFTHE_DRAGON_SCN - E02.mkv.part")])
        self.assertEqual(self.drive.ejected, ["/dev/sr0"])
        self.assertEqual(self.ui.errors, [])

    def test_excerpt_is_passed_to_handbrake(self) -> None:
        self.run_rip()
        self.assertEqual(option(self.handbrake.commands[0], "--stop-at"), "seconds:30")

    def test_progress_shows_each_step(self) -> None:
        self.run_rip()
        window = self.ui.windows[0]
        # A single audio language (French): one search per episode, on audio track 1.
        self.assertEqual([option(command, "--audio") for command in self.handbrake.searches], ["1", "1"])
        label = "PATH_OFTHE_DRAGON_SCN, episode 1/2: "
        self.assertEqual([text for _, text in window.updates[:4]], [
            label + "searching for forced subtitles (French), 50%",
            label + "encoding, 50%",
            label + "reading the subtitles on the DVD, 50%",
            label + "adding the subtitles to the film",
        ])
        # Search and subtitles = 10 % of the title each, encoding = 80 %; two episodes for the whole bar.
        self.assertEqual([round(u[0], 2) for u in window.updates], [2.5, 25, 47.5, 50, 52.5, 75, 97.5, 100])
        # The clock does not move: no speed measured, no estimate.
        self.assertEqual(window.remaining[:2], ["Time left: calculated as soon as encoding starts",
                                                "Time left: estimating…"])

    def test_subtitles_are_read_from_the_dvd_and_added_by_mkvmerge(self) -> None:
        self.run_rip()
        self.assertEqual(option(self.handbrake.commands[0], "--subtitle"), "none")
        self.assertEqual(self.dvd.reads, [{0}, {0}])  # French track 1 = DVD stream 0
        self.assertEqual(track_names(self.muxer.commands[0]), ["French"])  # search found nothing: no forced
        self.assertIn("Subtitles French: 1 read from the DVD (stream 0)", self.journal())

    def test_forced_track_keeps_only_flagged_images(self) -> None:
        self.handbrake.forced_found = ForcedTrack(number=1, flagged_only=True)
        self.dvd.units[0] = [SubtitleUnit(1.0, subtitle_unit()), SubtitleUnit(5.0, subtitle_unit(forced=True))]
        self.run_rip()
        self.assertEqual(track_names(self.muxer.commands[0]), ["French", "French (forced)"])
        self.assertIn("Subtitles French: 2 read from the DVD", self.journal())
        self.assertIn("Subtitles French (forced): 1 read from the DVD", self.journal())

    def test_file_named_after_tmdb(self) -> None:
        self.movie_database.match = TmdbMatch("Path of the Dragon", "en", 2009, series=True)
        self.run_rip()
        self.assertEqual(self.ui.questions[0][1], "Path of the Dragon (2009)")
        self.assertEqual(sorted(p.name for p in (Path(self._tmp.name) / "films").iterdir()),
                         ["Path of the Dragon (2009) - E01.mkv", "Path of the Dragon (2009) - E02.mkv"])
        self.assertEqual(self.ui.windows[0].text, "Encoding Path of the Dragon (2009)")
        self.assertIn("TMDb: Path of the Dragon, 2009, series (original language en)", self.journal())

    def test_film_on_tmdb_rips_the_main_title_only(self) -> None:
        """Two long titles look like episodes, but TMDb knows a film: the extra is not ripped."""
        self.movie_database.match = TmdbMatch("Path of the Dragon", "en", 2009)
        self.run_rip()
        self.assertEqual(self.ui.questions[0][3], 1)  # a single title announced in the question
        self.assertEqual(len(self.handbrake.encoded), 1)
        self.assertEqual(sorted(p.name for p in (Path(self._tmp.name) / "films").iterdir()),
                         ["Path of the Dragon (2009).mkv"])
        self.assertIn("TMDb: Path of the Dragon, 2009, film", self.journal())

    def test_name_typed_in_the_question_is_cleaned(self) -> None:
        self.ui.film_name = "La Voie : du dragon / 2"
        self.run_rip()
        films = sorted(p.name for p in (Path(self._tmp.name) / "films").iterdir())
        self.assertEqual(films, ["La Voie - du dragon - 2 - E01.mkv", "La Voie - du dragon - 2 - E02.mkv"])

    def test_subtitle_read_failure_removes_the_work_file(self) -> None:
        self.dvd.read_error = EncodeError("Read error on the DVD (sector 12).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(list((Path(self._tmp.name) / "films").iterdir()), [])
        self.assertIn("Read error on the DVD", self.error_message())

    def test_forced_track_found_by_the_search_is_encoded(self) -> None:
        self.handbrake.forced_found = ForcedTrack(number=1, flagged_only=False)
        self.run_rip()
        command = self.muxer.commands[0]
        # Track 1, the only French one, is the dedicated forced track: not kept a second time as the full one.
        self.assertEqual(track_names(command), ["French (forced)"])
        self.assertIn("Subtitles French (forced): 1 read from the DVD", self.journal())  # whole dedicated track
        self.assertIn("Forced subtitles (fr): DVD track 1 (dedicated track, kept whole)", self.journal())

    def test_forced_tracks_flagged_on_the_dvd_are_not_searched(self) -> None:
        self.handbrake.scan_result = parse_scan_output(
            (FIXTURES / "scan_star_wars_episode_vi.txt").read_text(encoding="utf-8"))
        self.run_rip()
        self.assertEqual(self.handbrake.searches, [])
        self.assertEqual(self.dvd.reads, [{2, 0, 14, 16}])  # HandBrake tracks 3, 1, 15, 17
        self.assertEqual(track_names(self.muxer.commands[0]),
                         ["French", "English", "English (forced)", "French (forced)"])
        self.assertIn("Forced subtitles (fr): DVD track 17 (flagged as forced on the DVD, kept whole)",
                      self.journal())

    def test_no_forced_track_when_the_search_finds_nothing(self) -> None:
        self.run_rip()
        self.assertNotIn("French (forced)", track_names(self.muxer.commands[0]))

    def test_journal(self) -> None:
        self.run_rip()
        journal = self.journal()
        self.assertIn("titles [1, 2] chosen", journal)
        self.assertIn("TMDb: no result", journal)
        self.assertIn("original language en, audio [2:en, 1:fr]", journal)
        self.assertIn("DVD ejected.", journal)

    def test_not_a_video_dvd(self) -> None:
        self.drive.video_dvd = False
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.ui.questions, [])
        self.assertEqual(self.drive.ejected, [])
        self.assertEqual(self.ui.errors, [])  # started by the service: silent

    def test_not_a_video_dvd_started_from_the_desktop(self) -> None:
        self.drive.video_dvd = False
        self.assertEqual(self.run_rip(from_desktop=True), rip.EXIT_OK)
        self.assertIn("is not a video DVD", self.error_message())
        self.assertEqual(self.ui.questions, [])

    def test_from_the_desktop_asks_with_the_countdown(self) -> None:
        """"Rip with grinrip" asks the usual question, with its delay: the rip starts without the user."""
        self.assertEqual(self.run_rip(from_desktop=True), rip.EXIT_OK)
        self.assertEqual(len(self.ui.questions), 1)
        self.assertEqual(self.ui.questions[0][2], 30)  # the default delay

    def test_refused_stops_without_ejecting(self) -> None:
        self.ui.answer = False
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)
        self.assertEqual(self.handbrake.encoded, [])
        self.assertEqual(self.drive.ejected, [])

    def test_refused_disc_remounted_soon_after_is_not_asked_again(self) -> None:
        self.ui.answer = False
        self.run_rip()
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)  # started again by the DVD remount
        self.assertEqual(len(self.ui.questions), 1)
        self.assertEqual(self.handbrake.scans, 1)

    def test_preparation_window_before_the_question(self) -> None:
        self.config.write_text(self.config.read_text(encoding="utf-8")
                               + "[transfer]\nenabled = yes\nhost = myserver\nremote_path = /films\n",
                               encoding="utf-8")
        self.run_rip()
        self.assertEqual(self.ui.events[:3], ["preparation shown", "preparation closed", "question"])
        preparation = self.ui.preparations[0]
        self.assertEqual(preparation.text, "Preparing the DVD PATH_OFTHE_DRAGON_SCN…")
        # The copy is enabled, but the network disk is not checked: only the final copy can fail.
        self.assertEqual(preparation.steps, ["Reading the DVD…", "Searching for the film on TMDb…"])

    def test_ignored_during_the_scan(self) -> None:
        self.ui.ignore_at = "Reading the DVD…"
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)
        self.assertEqual((self.handbrake.scans, self.ui.questions, self.ui.errors), (0, [], []))
        self.assertEqual(self.drive.ejected, [])
        self.assertIn("Rip ignored by the user", self.journal())

    def test_ignored_during_tmdb_then_not_asked_again_when_remounted(self) -> None:
        self.ui.ignore_at = "Searching for the film on TMDb…"
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)
        self.assertEqual((self.ui.questions, self.handbrake.encoded, self.drive.ejected), ([], [], []))
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)  # started again by the DVD remount
        self.assertEqual((self.handbrake.scans, len(self.ui.preparations)), (1, 1))

    def test_refused_disc_is_asked_again_later(self) -> None:
        self.ui.answer = False
        self.run_rip()
        self.clock.now += 3600  # one hour later
        self.run_rip()
        self.assertEqual(len(self.ui.questions), 2)

    def test_disc_vanishing_during_scan_is_silent(self) -> None:
        self.handbrake.scan_error = ScanError("HandBrakeCLI could not scan the DVD (code 2).")
        self.drive.presence = [True, False]  # present at start, gone after the scan
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.ui.errors, [])
        self.assertEqual(self.drive.ejected, [])

    def test_disc_vanishing_during_a_successful_scan_is_silent(self) -> None:
        self.drive.presence = [True, False]  # truncated scan: result ignored
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.ui.questions, [])
        self.assertEqual(self.ui.errors, [])
        self.assertEqual(self.drive.ejected, [])

    def test_scan_failure_on_a_present_disc_is_reported(self) -> None:
        self.handbrake.scan_error = ScanError("HandBrakeCLI could not scan the DVD (code 2).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertIn("code 2", self.error_message())
        self.assertEqual(self.drive.ejected, ["/dev/sr0"])

    def test_cancelled_encoding_stops_without_ejecting(self) -> None:
        self.handbrake.encode_error = EncodeCancelled()
        self.assertEqual(self.run_rip(), rip.EXIT_CANCELLED)
        self.assertEqual(self.drive.ejected, [])
        self.assertEqual(self.ui.errors, [])

    def test_encoding_failure_ejects_and_shows_error(self) -> None:
        self.handbrake.encode_error = EncodeError("HandBrakeCLI failed (code 3).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(self.drive.ejected, ["/dev/sr0"])
        message = self.error_message()
        self.assertIn("HandBrakeCLI failed (code 3).", message)
        self.assertIn("The DVD has been ejected.", message)
        self.assertIn("grinrip.log", message)
        self.assertIsNone(self.ui.errors[0][1])  # nothing to fix in the configuration

    def test_disc_removed_during_the_rip(self) -> None:
        """Tray opened during the forced subtitle search: HandBrake fails because the DVD is gone."""
        self.handbrake.encode_error = EncodeError("HandBrakeCLI failed (code 3).")
        self.drive.presence = [True, True]  # present at the start and after the scan, then gone
        self.drive.video_dvd = False
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(self.drive.ejected, [])  # nothing left to eject
        message = self.error_message()
        self.assertIn("the DVD was removed from the drive", message)
        self.assertNotIn("code 3", message)
        self.assertIn("the DVD was removed from the drive: HandBrakeCLI failed (code 3).", self.journal())

    def test_invalid_config_offers_the_editor(self) -> None:
        self.config.write_text("[general]\ndialog_timeout = vingt\n", encoding="utf-8")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertIn("dialog_timeout", self.error_message())
        self.assertEqual(self.ui.errors[0][1], self.config)

    def test_unexpected_error_is_logged(self) -> None:
        self.handbrake.scan_error = RuntimeError("bug")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertIn("unexpected error", self.error_message())
        self.assertIn("RuntimeError: bug", self.journal())

    def test_disc_not_ejected_then_remounted_is_not_ripped_again(self) -> None:
        self.drive.eject_works = False
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.run_rip(), rip.EXIT_OK)  # started again by the DVD remount
        self.assertEqual((len(self.ui.questions), self.handbrake.scans), (1, 1))
        self.assertEqual(self.drive.ejected, ["/dev/sr0", "/dev/sr0"])  # ejection tried again
        self.assertIn("already ripped, not ejected", self.journal())

    def test_disc_ejected_at_the_second_start_is_ripped_again_when_inserted_again(self) -> None:
        self.drive.eject_works = False
        self.run_rip()
        self.drive.eject_works = True
        self.run_rip()  # remounted: ejected this time
        self.run_rip()  # inserted again by the user
        self.assertEqual(len(self.ui.questions), 2)

    def test_ejected_disc_inserted_again_is_ripped_again(self) -> None:
        self.run_rip()
        self.run_rip()
        self.assertEqual(len(self.ui.questions), 2)

    def test_failed_ejection_is_not_announced(self) -> None:
        self.drive.eject_works = False
        self.handbrake.encode_error = EncodeError("failure")
        self.run_rip()
        self.assertNotIn("ejected", self.error_message())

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
        self.network_copy.copy_error = TransferError("failure")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(self.opened_location(), str(Path(self._tmp.name) / "films"))

    def test_file_manager_failure_is_not_fatal(self) -> None:
        self.enable_open_destination()
        self.file_manager.error = FileNotFoundError("thunar")
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertIn("Cannot open the folder", self.journal())

    def test_episodes_are_copied_after_ejection(self) -> None:
        self.enable_transfer()
        self.network_copy.before_copy = lambda: self.assertEqual(self.drive.ejected, ["/dev/sr0"])
        self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual([path.name for path in self.network_copy.copied],
                         ["PATH_OFTHE_DRAGON_SCN - E01.mkv", "PATH_OFTHE_DRAGON_SCN - E02.mkv"])
        self.assertEqual(self.ui.windows[1].updates[-1], (100, "Copy finished."))
        self.assertIn("Copied to myserver: PATH_OFTHE_DRAGON_SCN - E02.mkv", self.journal())

    def test_copy_failure_keeps_the_local_file(self) -> None:
        self.enable_transfer()
        self.network_copy.copy_error = TransferError("sftp to myserver failed (code 1).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(self.drive.ejected, ["/dev/sr0"])
        self.assertEqual(len(self.network_copy.copied), 1)  # no other attempt after a failure
        message = self.error_message()
        self.assertIn("copy to myserver failed: sftp to myserver failed (code 1)", message)
        self.assertIn("PATH_OFTHE_DRAGON_SCN - E01.mkv", message)
        self.assertIn("transfer.log", message)
        self.assertEqual(self.ui.errors[0][1], self.config)  # "Edit configuration" button

    def test_unreachable_network_disk_does_not_stop_the_rip(self) -> None:
        """Network disk unreachable (key refused): the film is ripped, the failed copy is reported at the end."""
        self.enable_transfer()
        self.network_copy.copy_error = TransferError("the folder myserver:/films is unreachable (Permission denied).")
        self.assertEqual(self.run_rip(), rip.EXIT_FAILED)
        self.assertEqual(len(self.handbrake.encoded), 2)
        self.assertEqual(len(self.ui.errors), 1)
        self.assertIn("copy to myserver failed: the folder myserver:/films is unreachable", self.error_message())

    def test_second_rip_while_one_is_running(self) -> None:
        with single_instance(self.log_dir) as alone:
            self.assertTrue(alone)
            self.assertEqual(self.run_rip(), rip.EXIT_OK)
        self.assertEqual(self.ui.questions, [])


if __name__ == "__main__":
    unittest.main()
