# Grinrip: implementation plan

The plan covers two versions:
- **Version 0, proof of concept (steps 0 to 18)**: grinrip on Linux Mint Xfce, run from the sources. Reference: [docs/poc-design.md](docs/poc-design.md).
- **Version 1, Debian package (steps 19 to 33)**: grinrip installable on Debian-based distributions, on several desktops. Reference: [docs/package.md](docs/package.md), in addition to poc-design.md.

Each step produces a short module and a way to test it. We only move on to the next step once the tests of the current step pass.

# Version 0: proof of concept

## Target tree

Tree of version 0. Since step 20, the modules are grouped into subpackages: see that step.

```
grinrip/
├── docs/
│   ├── poc-design.md     brief of the proof of concept (formerly grinrip.md)
│   └── package.md        brief of version 1
├── PLAN.md               this plan
├── CLAUDE.md             project conventions
├── src/
│   ├── grinrip.py        entry point: grinrip.py check | setup | rip <mount point>
│   └── grinrip/
│       ├── __init__.py
│       ├── cli.py        argument parsing, dispatch to the commands
│       ├── config.py     reading and creation of ~/.grinrip_config
│       ├── config_template.py  text of the default file (source of the default values)
│       ├── config_values.py    typed reading of the values (numbers, yes/no, languages…)
│       ├── deps.py       dependency check
│       ├── check.py      check command: shows the state of the configuration and of the dependencies
│       ├── install.py    setup command: dependencies, thunar-volman, configuration
│       ├── xfconf.py     reading and writing of Xfce settings (xfconf-query)
│       ├── volman.py     automatic launch by thunar-volman, backup and restore
│       ├── disc.py       video DVD detection, volume name, ejection
│       ├── ui.py         graphical interface: rip question, progress, error
│       ├── dialogs.py    GTK windows: rip question with countdown, error message
│       ├── progress_window.py  GTK progress window (separate process)
│       ├── scan.py       DVD scan with HandBrakeCLI --scan --json
│       ├── scan_report.py  scan command: summary of the tracks (diagnostics)
│       ├── langcodes.py  three-letter language codes (DVD) → two letters
│       ├── titles.py     choice of the titles to rip: main film or episodes of a series
│       ├── tmdb.py       original language lookup on TMDb
│       ├── language.py   choice of the original language (TMDb, then deduction from the tracks)
│       ├── tracks.py     audio track selection (and merge with the subtitles)
│       ├── subtitles.py  subtitle selection, including the "(forcés)" (forced) tracks per audio language
│       ├── naming.py     output file name (number added if it already exists)
│       ├── encode_command.py  building of the HandBrakeCLI command
│       ├── encode.py     encoding run, progress, cancellation, .part file
│       ├── hb_preset.py  preset from the configuration, re-imported without its automatic forced subtitle search
│       ├── forced_search.py  forced subtitle search by HandBrake, one pass per audio language
│       ├── transfer.py   copy to the network disk (rsync, scp or sftp) and remote folder check
│       ├── encode_jobs.py  encoding of all the titles, progress window
│       ├── delivery.py   end of the rip: copy of the films, opening of the films folder
│       ├── read_progress.py  progress of a copy, read from /proc/PID/fdinfo
│       ├── config_writer.py  in-place modification of ~/.grinrip_config (step 14)
│       ├── config_fields.py  description of the settings for the editor (step 15)
│       ├── config_window.py  GTK configuration window, tabs (step 16)
│       ├── config_widgets.py GTK fields by setting type (step 16)
│       ├── network_places.py SFTP disks mounted or bookmarked in Thunar, to pre-fill the copy
│       ├── config_checks.py  tests of the TMDb key and of the network disk (step 17)
│       ├── check_button.py   "Tester" button and its result, test outside the interface thread (step 17)
│       ├── desktop.py    menu entry, icon and detached launch of the editor (step 18)
│       ├── disc_scan.py  scan discarded if the DVD is unmounted in the meantime (drive that reloads it)
│       ├── refusals.py   memory of the last "Non": remounted DVD not offered again
│       └── rip.py        sequence of the complete scenario
└── tests/
    ├── fixtures/         recorded HandBrakeCLI outputs, fake DVDs
    └── test_*.py         one test file per module
```

Running the tests: `python3 -m unittest discover -s tests -t .` from the project root.

## Steps

### Step 0: skeleton ✅ 🕐 2026-12-07 23:25

- Create the tree, `src/grinrip.py`, `cli.py` with the three empty subcommands.
- **Test:** `python3 src/grinrip.py --help` shows the subcommands; `python3 -m unittest` runs without error (no tests).

### Step 1: configuration (`config.py`) ✅ 🕐 2026-12-07 23:25

- Default values of all the settings of the brief: destination, preset, subtitle languages, TMDb API key, dialog timeout (30 s), SFTP copy (disabled, host, remote path, rsync or scp method).
- Reading of the INI file with `configparser`; missing values take the default value.
- Writing of the commented file with the default values if it does not exist; an existing file is never overwritten.
- **Test (unit):** with a temporary `HOME`: file creation, re-reading, value changed by hand taken into account, existing file not overwritten.

### Step 2: dependency check (`deps.py`, `check` command) ✅ 🕐 2026-12-07 23:25

- Check the presence of: `HandBrakeCLI`, PyGObject and GTK 3, `eject`, `xfconf-query`, `thunar-volman`, `libdvdcss` (decryption of commercial DVDs), and, if the SFTP copy is enabled, `rsync` or `scp`.
- For each missing one, give the package to install (for example `handbrake-cli`, `libdvd-pkg`).
- Non-zero exit code if a required dependency is missing.
- **Test (unit):** with a controlled `PATH`, detection of a present tool and of a missing tool.
- **Test (manual):** on this PC, `grinrip.py check` must report that `handbrake-cli` is missing (observed on 2026-12-07).

### Step 3: installation (`install.py`, `setup` command) ✅ 🕐 2026-12-07 23:25

- Run the check of step 2. If packages are missing, show the `sudo apt install …` command and ask for confirmation before running it.
- Configure thunar-volman with `xfconf-query` (`thunar-volman` channel):
  - `thunar` channel: `/misc-volume-management` set to `true` (volume management by Thunar);
  - `/automount-media/enabled` and `/autoplay-video-cds/enabled` set to `true`;
  - `/autoplay-video-cds/command` = `python3 <path>/src/grinrip.py rip %m` (`%m`: mount point).
  - Save the former values to `~/.local/state/grinrip/xfconf-backup.json` so that they can be restored (`setup --undo`). An existing backup is never replaced.
- Write `~/.grinrip_config` if it does not exist (step 1).
- Create the destination folder.
- **Test (manual):** `xfconf-query -c thunar-volman -p /autoplay-video-cds/command` shows the grinrip command; `setup --undo` restores the original values; a second `setup` changes nothing.

### Step 4: disc detection (`disc.py`) ✅ 🕐 2026-12-07 23:25

- Video DVD: presence of the `VIDEO_TS` folder at the mount point; otherwise (audio CD, data disc), silent stop.
- Volume name: file system label (`lsblk -no LABEL`), cleaned up to be used as a file name.
- Device: read from `/proc/self/mounts` using the mount point.
- Ejection: `eject <device>`.
- **Test (unit):** fake mount points in `tests/fixtures` (with and without `VIDEO_TS`), cleanup of volume names.
- **Test (manual):** with a real DVD, then a CD.

### Step 5: dialogs (`ui.py`) ✅ 🕐 2026-12-07 23:25

- The whole interface is in GTK 3 (PyGObject); zenity, used at first, could not show a countdown.
- Rip question "Ripper ce DVD ?" ("Rip this DVD?") with the "Oui" ("Yes") and "Non" ("No") buttons and a countdown of the remaining seconds (30 s by default): when the timeout expires, the answer counts as yes.
- Progress window fed by the encoding, with an estimate of the remaining time; "Annuler" ("Cancel") asks for confirmation.
- Error message.
- **Test (manual):** a hidden demo command (`grinrip.py demo-ui`) shows each window; check "Oui", "Non" and no answer.

### Step 6: DVD scan (`scan.py`) ✅ 🕐 2026-12-07 23:25

- `HandBrakeCLI --input <mount point> --scan --main-feature --json`, then extraction of the main title, of its audio tracks (language, channels, attributes including "commentary") and of its subtitles (language, attributes: forced, deaf and hard of hearing).
- To check on real DVDs: how HandBrake flags commentary tracks and subtitles for the deaf and hard of hearing.
- **Test (unit):** on JSON outputs recorded from several real DVDs, placed in `tests/fixtures`.
- **Test (manual):** `grinrip.py scan <mount point>` (diagnostic command) shows the summary of the tracks.

### Step 6 bis: choice of the titles (`titles.py`) ✅ 🕐 2026-12-07 23:25

- The scan returns all the titles and the number of the main film.
- Series DVD: at least two titles ≥ 20 min (`episode_min_minutes` setting), without duplicates (same duration within 2 s) or titles shorter than half the longest one → all these titles; otherwise, the main film.
- Pure logic.
- **Test (unit):** film alone, film + making-of, series, duplicated fake titles (protected DVD), recorded real DVD (two episodes).

### Step 7: original language (`tmdb.py`, `language.py`) ✅ 🕐 2026-12-07 23:25

- `tmdb.py`: search by cleaned volume name, returns the `original_language` field; no network error may interrupt the rip.
- `language.py`: TMDb, then deduction from the tracks following the rules of the brief.
- **Test (unit):** all the deduction cases of the brief (fr+ko, fr+en+es, fr+en, fr alone, neither of the two, TMDb language missing from the disc); simulated TMDb (answer found, not found, network error).
- **Test (manual):** a real search with an API key.

### Step 8: track selection (`tracks.py`) ✅ 🕐 2026-12-07 23:25

- Audio: original language first and default, French second, "French original" case, "no French" case, exclusion of commentaries, of audio description and of 5.1 with its per-language exception.
- Subtitles: French, English, then versions for the deaf and hard of hearing; forced subtitles kept; no default track.
- Pure logic, no external call.
- **Test (unit):** one test per rule of the brief; this is the most covered step.

### Step 9: file name (`naming.py`) ✅ 🕐 2026-12-07 23:25

- `<destination>/<VOLUME_NAME>.mkv` (`_E01`, `_E02`… for episodes), then `-2`, `-3`… if the file exists.
- **Test (unit):** in a temporary folder.

### Step 10: encoding (`encode.py`) ✅ 🕐 2026-12-07 23:25

- Building of the HandBrakeCLI command: "Fast 1080p30" preset, MKV container, H.264, stereo audio tracks, VobSub subtitles, `--title <number>` (title chosen at step 6 bis), forced subtitles, no default subtitle.
- One encoding per title for series DVDs; the progress shows the current episode.
- Run with reading of the progress (percentage) passed on to `ui.py`.
- Test option `--extrait <seconds>` (through `--stop-at`) to encode only the beginning of the film.
- **Test (unit):** the command built for given tracks.
- **Test (manual):** encoding of a 60 s excerpt, then check of the tracks with `ffprobe` or VLC.

### Step 11: complete scenario (`rip.py`, `rip` command) ✅ 🕐 2026-12-07 23:32

- Sequence: video DVD? → rip question → scan → original language → tracks → name → encoding → ejection; on error: ejection and message.
- Log in `~/.cache/grinrip/grinrip.log` to diagnose automatic launches.
- **Test (manual):** `grinrip.py rip <mount point>` by hand, then insertion of a DVD to check the launch by thunar-volman; test the refusal ("Non") and a deliberately caused error.

### Step 12: SFTP copy (`transfer.py`) ✅ 🕐 2026-12-08 00:27

- If enabled: `rsync -e ssh`, `scp` or `sftp` (upload as `.part` then rename) to `host:path`, with an SSH key, after the encoding; the local file is kept; a copy failure is reported without losing the file.
- **Test (unit):** the command built.
- After the DVD is recognized and scanned, before the rip question: check that the remote folder is reachable (`sftp` + `cd`, or `ssh test -d` for rsync); otherwise failure, with a message that offers to disable the copy or to fix its settings.
- Optional final step (`open_destination`, enabled by default): opening of the films folder in Thunar, remote (`sftp://host/path`) if the copy succeeded, local otherwise.
- **Test (manual):** copy to `localhost` or to the real network disk.

### Step 13: validation on other DVDs

To do once all the steps are developed. For each DVD: `grinrip.py scan <mount point>`, save the raw HandBrakeCLI output in `tests/fixtures/`, add a test, then do a complete rip.

- Film with a commentary track: check that HandBrake flags it (`Commentary` attribute). Easy Rider: its commentary (track 6, English stereo) is flagged neither in its name nor in its attributes; the rip of 2026-12-20 kept it instead of the film's English 5.1 track (1). Fixed at step 26 septies bis (first track of each language); a new rip of Easy Rider must confirm it.
- Film with subtitles for the deaf and hard of hearing: check the `ClosedCaption` attribute. ✅ Shang-Chi: track 1 "English Closed Caption" flagged; left out of the rip by `hearing_impaired = no`.
- Film with forced subtitles (passages in a foreign language, for example a scene in Elvish): check that the "(forcés)" track of the original language does contain these subtitles and is shown automatically in VLC and on the TV, and that the French one is shown when selected.
- Film with an audio description track: check the `VisuallyImpaired` attribute. ✅ Shang-Chi: track 2 flagged, not kept.
- Film with a 5.1 track: check the number of channels and the conversion to stereo.
- Film whose original language is not English (Spanish, Korean…) and French film: check the original language (TMDb and deduction). ✅ Affreux, sales et méchants (Italian): Italian first after the TMDb fix (dubbing language counted last); Le Sel de la Terre (French): French by TMDb. The search took its track 1 (translation of the passages in Portuguese), also kept as the full French track: twice the same track; fixed in `tracks/subtitles.py` (the full track becomes another track of the language). ✅ New rip: "Français" from track 2 (1,416 subtitles), "Français (forcés)" from track 1 (113), checked while watching.
- Subtitle track whose language the DVD does not declare (Mean Streets, volume `DVDVolume`: a single track, `und`, French in fact): it was left out, so the film had no subtitles. Fixed: when the DVD has no track in a wanted language, its first track of undetermined language is kept, named "Unknown language", not shown by default. ✅ New rip on another PC (2026-12-21): the file has the VobSub track, `und`, "Langue inconnue", not default; French subtitles, in time, checked while watching.
- Series DVD: check the episode detection; protected DVD with fake titles: check the duplicates.
- Forced subtitles in a dedicated, unflagged track (Deadpool, tracks 15 to 22): HandBrake search run by grinrip for each audio language, before the encoding; check the "(forcés)" tracks while watching. ✅ Affreux, sales et méchants: the search found track 3 (dedicated, unflagged), a single subtitle: the French title card over the Italian credits.
- Forced subtitles in dedicated tracks flagged as forced (Star Wars VI, tracks 15 to 18): taken directly, kept whole, without HandBrake search (which picked the full French track for a single flagged image); check the "(forced)" tracks while watching. ✅ Star Wars VI: subtitles read from the DVD (step 26 bis), forced English and French tracks right in Jabba's palace. ✅ Shang-Chi (tracks 9 to 11): forced English and French tracks right on the Mandarin passages, English one shown by default.
- DVD reloaded by the drive during the scan (Deadpool: unmounted then remounted, grinrip launched again): no second rip question after "Non", truncated scan discarded.
- Film with a making-of longer than 20 min: check that it is not taken for an episode.
- Audio CD and data disc: check that grinrip stops without asking anything. ✅ audio CD and blank CD-R: no filesystem, ignored by `watch` without a question; data disc not tested (none at hand).

## Configuration editor

Graphical editor of `~/.grinrip_config` (see "Éditeur de configuration" in the brief). Decisions:
- launched from an entry in the applications menu, by the `grinrip.py config` command and by a "Modifier la configuration" ("Edit configuration") button in the error messages that depend on it;
- saved by in-place modification: only the lines of the changed settings change, comments and manual additions are kept, a backup copy is made first;
- window with tabs, one per section of the file;
- "Tester" ("Test") buttons for the TMDb key and for the network disk.

### Step 14: writing the configuration (`config_writer.py`) ✅ 🕐 2026-12-08 01:30

- Pure function: file text + changed settings → new text. The value is replaced on the `key = value` line of the right section; a missing setting is added at the end of its section; a missing section is added at the end of the file. Comments, order, blank lines and unchanged settings stay identical, byte for byte.
- The new text is validated with the rules of `config.py` (reading from a text) before any writing: an invalid value is never saved.
- Writing: backup copy `~/.grinrip_config.bak`, then writing to a temporary file that is renamed (never a half-written file).
- The CLAUDE.md rule "never overwrite `~/.grinrip_config`" is made more precise: only the editor modifies it, at the user's explicit request ("Enregistrer" ("Save")), in place and after a backup.
- **Test (unit):** comments kept, value changed, setting and section added, invalid value refused without writing, backup created, missing file created from the template.

### Step 15: description of the settings (`config_fields.py`) ✅ 🕐 2026-12-08 01:32

- For each setting: section, key, label and help in French (taken from the comments of the template), field type (folder, number with bounds and unit, choice from a list, yes/no, list of languages, text, secret key), and conversion between value and file text.
- Pure logic, no GTK.
- **Test (unit):** each setting of the template has a description, and the other way round; round trip value → text → value for each type.

### Step 16: configuration window (`config_window.py`, `config_widgets.py`) ✅ 🕐 2026-12-08 01:37

- GTK window with the Grinrip icon: one tab per section ("Général" ("General"), "Encodage" ("Encoding"), "Audio", "Sous-titres" ("Subtitles"), "TMDb", "Copie réseau" ("Network copy")), one field per setting with its help as a tooltip; "Annuler" and "Enregistrer" buttons.
- Fields: folder chooser, numeric field, drop-down list (encoding speed, copy method, languages), switch, masked field for the TMDb key.
- "Copie réseau" tab: the fields are greyed out as long as the copy is disabled. A chooser offers the SFTP disks mounted or bookmarked in Thunar (`network_places.py`) and pre-fills server, port, folder and `sftp` method. Optional `port` setting (empty: the one from `~/.ssh/config`).
- On save: validation (step 14); on error, a clear message and nothing is written. Closing with unsaved changes asks for confirmation.
- **Test (unit):** reading and writing of the field values, if a display is available (test skipped otherwise).
- **Test (manual):** change each type of setting, save, read the file again (comments intact), then `grinrip.py check`.

### Step 17: test buttons (`config_checks.py`) ✅ 🕐 2026-12-08 01:43

- "Tester la clé TMDb" ("Test the TMDb key"): trial search; tells apart a refused key, an unavailable network and a valid key.
- "Tester le disque réseau" ("Test the network disk"): same check as before a rip (`check_remote`), with the values entered, even unsaved; shows the cause on failure.
- The tests run outside the interface thread, which stays responsive; the button is disabled during the test.
- **Test (unit):** messages according to the simulated answers (refusal, no network, success).
- **Test (manual):** correct then wrong TMDb key; reachable network disk then wrong folder.

### Step 18: entry points (`cli.py`, `desktop.py`, `ui.py`) ✅ 🕐 2026-12-08 02:00

- `grinrip.py config` command: opens the window.
- `setup` installs the "Grinrip – Configuration" menu entry (`~/.local/share/applications/`) and the icon (`~/.local/share/icons/hicolor/scalable/apps/`); `setup --undo` removes them.
- "Modifier la configuration" button in the error messages related to the configuration: invalid configuration and unreachable network disk. It starts the editor in a detached process.
- **Test (unit):** content of the `.desktop` file, installation and removal in a temporary home folder, button present only for the relevant errors.
- **Test (manual):** the entry appears in the Xfce menu with the icon; the button of an error opens the editor.

---

# Version 1: Debian package

The proof of concept is conclusive: grinrip rips, chooses the tracks, copies to the network disk and is configured in a window, on Linux Mint Xfce. Version 1 turns it into a `.deb` package for the distributions and desktops targeted by [docs/package.md](docs/package.md): Ubuntu, Linux Mint and Debian; GNOME, Cinnamon, Xfce, KDE Plasma and MATE.

Order of the steps: first the foundation (conventions, reorganization, dependency injection), which changes no behaviour; then the language (English, translation); then compatibility (launch, file manager, windows); finally the package and its tests. The remote test environment (desktop VMs on another PC) is set up as late as possible, just before the release (step 31): until then, everything is tested on the development PC (unit tests, containers, Xfce and real DVDs), and the manual checks under the other desktops are grouped in step 31. The container test environment (step 27) comes before the package (step 28): it checks on each targeted distribution that the unit tests pass and that the dependencies exist under the expected names, before `debian/control` lists them. Step 13 (validation on other DVDs) stays open and continues with version 1 (step 30).

## Manual tests left to do

Manual checks of finished code that could not be run yet. Remove an entry once it passes; the step is then marked done.

- **Step 24, launch by the user service** (needs a PC with a DVD drive): `python3 src/grinrip.py setup --undo` from v0.9.0 (`git checkout v0.9.0`) if setup was used there before, then `tools/install-user-service.sh` (or the package, step 30), then insert a video DVD: the rip question appears. Also check: an audio CD is ignored; a DVD left in the drive at login is not offered; if the desktop does not mount the disc, the service mounts it (otherwise `journalctl --user -u grinrip` says why). Under Xfce, check that the service starts at login (`systemctl --user status grinrip`).
- **Step 26, notification of the rip question and title bars**:
  - Checked on 2026-12-09 under GNOME (this development PC, Wayland), by a script without clicks: the notification is sent with "Ignorer" and "Ripper" and the "critical" urgency, and it is closed when the window is answered ("Oui", "Non") and when the countdown ends; the rip question has the GTK title bar with the Grinrip icon under GNOME, and none drawn by grinrip with `XDG_CURRENT_DESKTOP=XFCE`; the progress window opens and closes normally with both.
  - Left, under GNOME, by hand: `python3 src/grinrip.py demo-ui`, then "Ripper" and "Ignorer" in the notification answer and close the window; a click on the notification body brings the window forward (activation token); the notification stays on screen until answered. This also covers the GNOME check planned at step 31.
  - Under Xfce (X11), 2026-12-09: "Ripper" in the notification was lost (xfce4-notifyd sent the body action instead), fixed; then the notification was limited to Wayland. Left: no notification under Xfce, and the windows have the Xfce title bar, with the Grinrip icon.

## Priority tasks (before step 19)

- **GitHub repository:** ✅ 🕐 2026-12-09 00:57 — public repository [eNonsense/grinrip](https://github.com/eNonsense/grinrip) (default branch `develop`), with the `main`, `develop`, `v0` branches and the `v0.9.0` tag, pushed over HTTPS with `gh`. The history was rewritten before the first push so that every commit and the tag use the GitHub noreply address instead of the work address, and rewritten again to replace the internal network details (server name, account, address, folder) with example values; this repository's git configuration uses that address for new commits.

## Foundation

### Step 19: move to version 1 ✅ 🕐 2026-12-09 00:05

- Done: the proof of concept is frozen on the `v0` branch, tagged `v0.9.0`; `main` only receives released versions; development happens on `develop`. `v0` is merged into `develop`, whose history thus contains the `v0.9.0` tag.
- Update of CLAUDE.md: comments and manuals in English, application messages translated with gettext, commit messages in English; only docs/poc-design.md stays in French, PLAN.md and CLAUDE.md are in English; the package replaces the `setup` command.
- Version number in `grinrip/__init__.py`: `1.0.0.dev0` (shown by `--version`).
- **Test:** `python3 src/grinrip.py --version` shows the new version; all the tests pass.

### Step 20: modules grouped by domain ✅ 🕐 2026-12-09 00:13

Reorganization without behaviour change: the modules are grouped into subpackages, the tests follow the same tree (`tests/<subpackage>/test_<module>.py`, data in `tests/fixtures/`, path shared through `tests/__init__.py`).

```
src/grinrip/
├── __init__.py         version number
├── cli.py              argument parsing, dispatch to the commands (will assemble the services, step 21)
├── rip.py              sequence of the complete scenario
├── config/             ~/.grinrip_config
│   ├── settings.py       reading and creation (formerly config.py)
│   ├── template.py       text of the default file
│   ├── values.py         typed reading of the values
│   ├── writer.py         in-place modification
│   ├── fields.py         description of the settings for the editor
│   └── checks.py         tests of the TMDb key and of the network disk
├── disc/               the disc
│   ├── drive.py          video DVD or not, device, volume name, ejection (formerly disc.py)
│   ├── scan.py           scan with HandBrakeCLI --scan --json
│   ├── checked_scan.py   scan discarded if the DVD is unmounted in the meantime (formerly disc_scan.py)
│   ├── report.py         scan command (formerly scan_report.py)
│   ├── titles.py         main film or episodes
│   └── refusals.py       memory of the last "Non"
├── tracks/             the tracks
│   ├── langcodes.py      language codes
│   ├── tmdb.py           original language on TMDb
│   ├── language.py       choice of the original language
│   ├── selection.py      audio track selection (formerly tracks.py)
│   └── subtitles.py      subtitle selection
├── encoding/           the encoding
│   ├── jobs.py           titles to encode: tracks and output file
│   ├── naming.py         output file name
│   ├── preset.py         preset without automatic forced subtitle search (formerly hb_preset.py)
│   ├── forced_search.py  forced subtitle search
│   ├── command.py        HandBrakeCLI command (formerly encode_command.py)
│   ├── encode.py         run, progress, cancellation
│   └── run_jobs.py       encoding of all the titles (formerly encode_jobs.py)
├── delivery/           end of the rip
│   ├── transfer.py       copy to the network disk
│   ├── read_progress.py  progress of a copy
│   ├── network_places.py SFTP disks mounted or bookmarked
│   └── finish.py         copy of the films, opening of the folder (formerly delivery.py)
├── system/             the system
│   ├── deps.py, check.py dependencies, check command
│   ├── logs.py           log, single instance
│   ├── desktop.py        menu entry, detached launch of the editor
│   └── (install.py, xfconf.py, volman.py: setup command, removed at step 28)
└── ui/                 GTK 3 interface
    ├── interaction.py    rip question, progress, error (formerly ui.py)
    ├── dialogs.py        GTK windows
    ├── progress_window.py  progress window (separate process)
    ├── config_window.py, config_widgets.py, check_button.py   configuration editor
    ├── demo.py           demo of the windows (formerly ui_demo.py)
    └── grinrip.svg       icon
```

- Module names that repeat their package are shortened (`config/writer.py` rather than `config/config_writer.py`); a module imported as a whole takes its new name in the code (`drive.eject`, `interaction.ask_rip`).
- The command launched by thunar-volman and the menu entry do not change: `src/grinrip.py` stays the entry point.
- **Test:** all the tests pass with no change other than the imports; `python3 src/grinrip.py rip <mount point> --extrait 60` on a DVD gives the same file as before.

### Step 21: dependency injection ✅ 🕐 2026-12-09 00:21

- Each external tool is described by an interface (`typing.Protocol`): HandBrakeCLI, DVD drive (mounting, ejection), windows, file manager, network copy, TMDb, clock.
- `cli.py` assembles the real implementations and passes them to the scenario; the tests give it fake implementations instead of replacing functions with `mock.patch`.
- The graphical interface is only called through its interfaces: a future move to GTK 4 will only affect the `ui` package.
- Implementation:
  - `services.py`: one interface per tool (`UserInterface` and `Progress`, `Drive`, `HandBrake`, `NetworkCopy`, `FileManager`, `MovieDatabase`) and the clock, gathered in `Services`;
  - real implementations, next to the functions they wrap: `ui/interaction.py` (`GtkInterface`), `disc/drive.py` (`SystemDrive`), `encoding/handbrake.py` (`HandBrakeCli`), `delivery/ssh_copy.py` (`SshCopy`), `system/file_manager.py` (`Thunar`), `tracks/tmdb.py` (`Tmdb`); `cli.py` assembles them (`real_services`);
  - `rip.py`, `encoding/run_jobs.py`, `delivery/finish.py` and `disc/checked_scan.py` receive these services instead of importing the tools;
  - fake implementations in `tests/fakes.py`; `tests/test_services.py` checks that the real and fake implementations have the methods of their interface, with the same parameters.
- **Test:** the scenario tests (`test_rip.py`) no longer use `mock.patch`; all the tests pass.

## Language

### Step 22: comments and manuals in English ✅ 🕐 2026-12-09 00:31

- Comments, docstrings and log messages in English.
- README in English; any manuals in `docs/`, next to the briefs (installation, configuration, network disk).
- docs/poc-design.md stays in French; PLAN.md and CLAUDE.md are translated to English, like the README.
- Stay in French until step 23: everything the user sees (windows, error messages and the exceptions that lead to them, command output, command-line help, configuration file and menu entry), as well as the data (language and track names, such as "Français (forcés)"). The README quotes the texts shown in French, with their translation in parentheses.
- The internal values of the enumerations (`Answer`, `ErrorChoice`, `Kind`), never shown, switch to English.
- **Test:** all the tests pass (the log messages checked by the tests are updated).

### Step 23: translation of the messages (`i18n.py`) ✅ 🕐 2026-12-09 00:45

- Application messages (windows, errors, configuration editor, commands) written in English in the code, wrapped in `_()` (Python's `gettext` module).
- Complete French translation in `po/fr.po`, compiled to `.mo`; the language follows the system's (`LANGUAGE`, `LANG`).
- Translations looked up in `/usr/share/locale` once installed, in the project folder when run from the sources.
- The comments of the configuration file created by grinrip are translated too.
- Implementation:
  - `i18n.py`: `_()`, `ngettext()`, `N_()`; language from `LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`, as gettext reads them; chosen at the first translation, or with `use_language()`.
  - From the sources, `po/fr.po` is compiled in memory (`po_file.py`, pure Python): no `.mo` to build or commit. Installed, the `.mo` files of `/usr/share/locale` are used (compiled with `msgfmt` by the package, step 28).
  - `tools/update-po.sh`: extracts the messages (`xgettext`) into `po/grinrip.pot` and merges them into `po/fr.po` (`msgmerge`).
  - Configuration file: built from translated comment blocks (`config/template.py`); the default films folder is in the user's videos folder (`XDG_VIDEOS_DIR`: `~/Vidéos/grinrip` in French, `~/Videos/grinrip` in English) instead of a fixed French path.
  - Track names written into the MKV (language names, forced and hearing-impaired tracks) follow the user's language.
  - The tests run in English (`tests/__init__.py`).
- **Test (unit):** all the marked messages are in `fr.po` and translated; `LANGUAGE=fr` and `LANGUAGE=en` give the right language; no visible message escapes `_()` (search for French strings left in the code).
- **Test (manual):** the configuration editor and a deliberately caused error, in French then in English.

## Compatibility

### Step 24: launch by a user service (`watcher.py`)

- Small program that watches udisks over D-Bus (with Gio, already present through PyGObject): when an optical disc is inserted, it waits for it to be mounted (or asks udisks to mount it), then launches `grinrip rip <mount point>` in the session.
- systemd user service file (`grinrip.service`), started with the graphical session.
- thunar-volman is no longer configured; `setup` and `setup --undo` remain until step 28.
- **Test (unit):** reaction to simulated udisks events (video DVD, audio CD, ejection, remount of the same DVD).
- **Test (manual):** on the development PC, after `setup --undo`, the service launches grinrip when a DVD is inserted.

Done, except the manual test (the development PC has no DVD drive at the moment):
- `disc/watcher.py`: the rules, without D-Bus. Each new mount of a video DVD starts `grinrip rip`, as thunar-volman did, since `checked_scan.py` and `refusals.py` expect a launch after a drive reloads the DVD. One rip at a time: a DVD mounted during a rip starts when it ends, if still mounted. A disc already in the drive when the service starts is left alone until ejected. A disc still unmounted 3 seconds after insertion is mounted by the watcher, without asking for a password; never a disc unmounted after a mount (by `eject`, before the tray opens: found at step 31 on Mint, where the DVD was ripped twice). A disc without a file system (audio CD) is ignored.
- `disc/udisks.py`: reading of the udisks objects (Gio `DBusObjectManagerClient`, system bus) and mount request; `disc/watch.py`: `watch` command, GLib main loop, launch of the rip (`RipProcess`). Interfaces `DiscMonitor` and `RipLauncher` in `services.py`, fakes in `tests/fakes.py`.
- `data/grinrip.service`: user service (`ExecStart=/usr/bin/grinrip watch`, `WantedBy=graphical-session.target`, `KillMode=process` so that a rip survives a restart of the watcher). On the development PC, `tools/install-user-service.sh` installs it with the path of the sources (`--remove` to remove it). Log: `journalctl --user -u grinrip`.
- `setup` no longer configures thunar-volman; `setup --undo` still restores it. Dependencies: `udisks2` replaces `xfconf` and `thunar-volman`.
- Checked at step 31: Cinnamon (X11) does not start `graphical-session.target`, which GNOME and KDE start; the package therefore also installs an XDG autostart entry that starts the service (`data/autostart/grinrip.desktop`).

### Step 25: desktop file manager (`file_manager.py`) ✅ 🕐 2026-12-09 01:17

- Opening of the films folder with the file manager of the current desktop (`XDG_CURRENT_DESKTOP`: Nautilus, Nemo, Caja, Thunar, Dolphin), `sftp://` addresses included; failing that, the default application for folders, unless it is not a file manager (disk usage analyzer).
- Network disk chooser: in addition to the GTK bookmarks and the GVFS mounts, the Dolphin places (`~/.local/share/user-places.xbel`) and the hosts of `~/.ssh/config`; texts without "Thunar".
- **Test (unit):** choice of the file manager according to the desktop; reading of a sample `user-places.xbel` file and of a sample `~/.ssh/config` (aliases, `Include`, `Host *` discarded).

Done:
- `system/file_manager.py`: `DesktopFileManager` (replaces `Thunar`). Also LXQt (`pcmanfm-qt`), Budgie (`nemo`, else `nautilus`), Pantheon and COSMIC, best effort. The default application for folders is accepted only with the `FileManager` category: on the development PC, the disk usage analyzer, IntelliJ and Codium also declare folders. The `thunar` dependency is dropped: each desktop brings its file manager, and a missing one only leaves a warning in the log.
- `delivery/ssh_hosts.py`: hosts of `~/.ssh/config` and of its `Include` files, exact names only. `delivery/network_places.py`: Dolphin places, then SSH hosts, the latter without a folder (the folder already entered is kept) and left out when the host is already offered with a folder. Wording without "Thunar": "Known network disk".
- The remote folders mounted by KIO are not read (see package.md).

### Step 26: windows according to the desktop

- Title bar drawn by GTK under GNOME only; system title bar elsewhere.
- Rip question accompanied, under Wayland only (GTK display `GdkWaylandDisplay`), by a desktop notification (D-Bus `org.freedesktop.Notifications`) with the "Ripper" ("Rip") and "Ignorer" ("Ignore") buttons; answering through the notification closes the window, and the other way round; the countdown still applies.
- **Test (unit):** notification sent and answers received, with a fake bus; choice of the title bar according to the desktop.
- **Test (manual):** under GNOME (Wayland), rip question hidden by another window: the notification makes it possible to answer (step 31). Under Xfce (X11): no notification.
- Found under Xfce: xfce4-notifyd sends the body action ("default") instead of the button clicked when the notification has one; with this server (`GetServerInformation`), the body action is left out. Checked: "Ripper" in the notification answers "Yes".

Done, except the manual tests (see "Manual tests left to do"):
- `ui/title_bar.py`: title bar drawn by GTK when `XDG_CURRENT_DESKTOP` contains GNOME, system title bar otherwise; also holds the Grinrip icon (formerly in `dialogs.py` and duplicated in `progress_window.py`).
- `ui/notification.py`: `QuestionNotification` sends the notification with the "Ignore" and "Rip" buttons, plus a click on its body that brings the window forward; urgency "critical", so that GNOME keeps it on screen instead of moving it to the notification list. Without a notification server, or without buttons (capability `actions`), the window stays alone. `SessionNotifications`: the real server, over the session D-Bus (Gio).
- `ui/dialogs.py`: the rip question sends the notification (under Wayland only, `is_wanted`) and closes it once answered, from either side; the countdown is unchanged.

### Step 26 bis: subtitles read from the DVD ✅ 🕐 2026-12-09 14:24

Distribution builds of HandBrake place DVD subtitles at wrong times (see "Sous-titres lus sur le DVD" in the brief and the Debian note in package.md). HandBrake now encodes video and audio only; grinrip reads the subtitles from the DVD and muxes them with `mkvmerge`.

- `disc/ifo.py` (pure): from `VIDEO_TS.IFO` and the title's `VTS_xx_0.IFO`: VTS number, PGC of the title, its cells (VOB and cell identifiers, start time in the film, sectors; first angle only), palette (16 YCrCb colours → RGB), picture height (576 or 480), and the DVD subtitle stream of each HandBrake subtitle track (same order as HandBrake 1.7: per active stream, Wide Screen, then Letterbox and Pan&Scan if permitted, or 4:3; duplicates once).
- `disc/vob_subtitles.py` (pure): sector by sector, follows the navigation packs (cell, elapsed time in the cell, VOBU start PTS) and assembles the subtitle units of the wanted streams with their time in the film.
- `disc/spu.py` (pure): commands of a subtitle unit: empty unit (tiny area, shown 0.03 s, at the start of each cell), images flagged as forced.
- `disc/dvd_read.py`: reading of the title's sectors through libdvdread (`ctypes`), which decrypts with libdvdcss, with progress and cancellation (`DvdReader` service).
- `encoding/vobsub.py` (pure): `.idx` text and `.sub` data (MPEG-PS packs) of a track.
- `encoding/mux.py`: `mkvmerge` command (pure) and run (`Muxer` service): film encoded by HandBrake, plus one VobSub track per kept subtitle track, with name, language, default and forced flags.
- `encoding/command.py`: `--subtitle none`; the forced subtitle search (`forced_search.py`) is unchanged.
- `encoding/dvd_subtitles.py` (pure): DVD stream of each kept track; `.idx`/`.sub` files per track, without the empty units, with only the forced images for a "(forced)" track taken from a full one; track names (moved from `command.py`).
- `encoding/run_jobs.py`: per title: searches (`forced_step.py`), encoding to a hidden work file (`.NAME.video.mkv`), reading of the subtitles, mux into the final file; the work file and the VobSub files are removed in every case.
- `encoding/steps.py` (pure): steps of a title, their share of the bar and their amount of work; `encoding/title_progress.py`: bar, text and remaining time of the step in progress.
- Progress window: the step in progress is shown ("searching for forced subtitles (French)", "encoding", "reading subtitles from the DVD"); bar: 10 % per search, 10 % for the subtitles, the rest for the encoding.
- `encoding/estimate.py` (pure): remaining time computed by grinrip, step by step: reading steps (searches, subtitles) = title size / drive read speed (measured during these steps, 9 MB/s before any measure); encoding = speed measured since its start, applied to the following titles in proportion to their duration; unknown until the first encoding has started. The window shows the text it receives (`show_remaining`, replacing `pause_estimate`/`resume_estimate`).
- `check`: `mkvmerge` and libdvdread among the dependencies.
- **Test (unit):** IFO of Star Wars VI as fixtures (cells, angles, palette, streams of the 18 HandBrake tracks); synthetic sectors for the units (navigation, packets spread over several sectors, other angle skipped); empty and forced units; `.idx`/`.sub` written; `mkvmerge` command; estimate in each step; scenario with fake reader and muxer.
- **Test (manual):** 4-minute excerpt of Star Wars VI: the subtitles match the lines (Death Star scene, from 2:26); Jabba's palace (9:15 to 24:00, trial with the same chain): forced subtitles in English and French, at the right times, like the full tracks.

### Step 26 ter: file named after TMDb, name editable in the question ✅ 🕐 2026-12-09 21:00

The volume name can be misleading ("Affreux_DVD" for "Affreux, sales et méchants", "SHANG-CHI_AND_TLO T T R"). See "Format du fichier et destination" and "Question" in the brief.

- `tracks/tmdb.py`: the search asks for the titles in the dubbing language (`language=fr`) and keeps the year (release, or first broadcast of a series).
- `encoding/naming.py` (pure): proposed name "Title (year)", the volume name without a TMDb match; cleaning of the name (":" → " - ", "/", "\\" and "|" → "-", `* ? " < >` removed, no final dot or space, 200 characters at most); episodes "Name - E01".
- `rip.py`: TMDb before the question (it took place after); the name chosen names the files, the progress window and its texts.
- `ui/question.py` (split from `ui/dialogs.py`): "File name:" editable drop-down list: the proposed name, then the volume name, or a name typed by the user; opening the list, choosing in it or typing stops the countdown; Enter answers "Yes"; an emptied field keeps the proposed name.
- **Test (unit):** year and language of the TMDb search, proposed and cleaned names, episodes, scenario with a TMDb match and with a name typed by the user, answers of the question.
- **Test (manual):** "Affreux, sales et méchants (1976)" proposed for Affreux_DVD (✅ file named so); volume name chosen in the list, then a name typed: countdown stopped, file named as chosen. ✅ Countdown stopped on opening the list (first version: on typing only), volume name returned.

### Step 26 quater: DVD removed during the rip ✅ 🕐 2026-12-09 20:28

The tray opened during the forced subtitle search (Le Sel de la Terre): HandBrake failed for lack of a disc, and grinrip showed "HandBrakeCLI failed while searching for forced subtitles (code 3)".

- `disc/ejection.py` (moved from `rip.py`): ejection, error message after a failure, message for a DVD removed from the drive.
- `rip.py`: after an encoding error (search, encoding, reading of the subtitles), if the DVD is no longer in the drive, "The rip stopped: the DVD was removed from the drive", without trying to eject.
- **Test (unit):** scenario with a DVD that disappears after the scan.

### Step 26 quinquies: preparation window

Mounting a protected DVD, its scan and the TMDb search can take a minute or more, with nothing on screen before the question. See "Déroulement d'un rip" in the brief.

- `ui/preparation_window.py` (separate GTK process, like the progress window): "Preparing the DVD …", the step in progress, the Grinrip disc with its green reflection turning (`ui/disc_animation.py`, pure: SVG frames of the icon, drawn by librsvg; a GTK spinner without it), "Ignore" button. `ui/window_process.py`: what the progress and preparation windows share (process, input, cancellation).
- `rip.py`: the window is open from the scan to the TMDb search (steps: reading the DVD, checking the network disk, searching TMDb), closed before the question or on an error. "Ignore" (or closing the window) is a "No": refusal remembered, no ejection.
- `disc/scan_runner.py`: the HandBrakeCLI scan is checked every half second and stopped on "Ignore". `delivery/remote_check.py`: the network disk check, moved from `rip.py` (removed in step 26 septies).
- **Test (unit):** window before the question with its steps, "Ignore" during the scan (HandBrake not waited for) and during TMDb (not asked again on remount), scan command stopped, animation frames, window process.
- **Test (manual):** `grinrip demo-ui`, then a protected DVD: the window shows from the insertion to the question; "Ignore" during the scan stops grinrip without ejecting.

### Step 26 sexies: a film on TMDb is not a series DVD

A film DVD with long extras was taken for a series DVD (two "episodes", tested on another PC), although TMDb found the film.

- `tracks/tmdb.py`: `TmdbMatch.series` (TMDb "tv").
- `rip.py`: the TMDb search before the choice of the titles; `disc/titles.py`: a film found on TMDb rips the main title alone; without a match, or for a series, the episode rule.
- **Test (unit):** extras longer than half the film, with and without a film match; scenario with a film match on a DVD that looks like a series.
- **Test (manual):** the DVD of the other PC.

### Step 26 septies: an unreachable network disk does not stop the rip

Easy Rider: the SSH key was refused by the network disk, and grinrip ejected the DVD before the question. The copy is a last step: it must not prevent the rip.

- `delivery/remote_check.py` removed, with `NetworkCopy.check` and the "Checking the network disk…" step of the preparation window.
- `delivery/finish.py`: the message of a failed copy offers "Edit configuration".
- **Test (unit):** network disk unreachable: both episodes encoded, one error at the end; preparation without the check.

### Step 26 septies bis: the first audio track of each language

Easy Rider: the English audio kept was a commentary. The DVD has an English 5.1 track (1), then an English stereo track (6) that is a commentary, flagged neither in its name nor in its attributes; the rule "stereo preferred over 5.1" took it.

- `tracks/selection.py`: for each language, the first usable track in DVD order (a 5.1 track is converted to stereo by the encoding).
- **Test (unit):** first track of each language; real Easy Rider scan: tracks 1 (en) and 2 (fr).
- **Test (manual):** new rip of Easy Rider, the English audio is the film's.

### Step 26 nonies: grinrip's own TMDb key

The film search should work without any step from the user. Like Kodi or Jellyfin, grinrip ships an application key; the personal key of the configuration is the fallback. The TMDb terms neither allow nor forbid it expressly (checked 2026-12-20); they require an attribution.

- `tracks/tmdb_key.py`: `PROJECT_API_KEY`; `tracks/tmdb.py`: `effective_key`, the personal key if there is one, otherwise grinrip's.
- `config/checks.py`: without a personal key, the "Test" button tests grinrip's key; refused, it asks for a personal key. Configuration comment updated.
- To do: create the application account on TMDb and put its key in `PROJECT_API_KEY`.
- The TMDb attribution, required by its terms: "This program uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.", with an approved TMDb logo (`ui/tmdb.svg`, "Primary short (blue)"), in the "About" tab of the configuration editor (`ui/about_page.py`) and the "Credits" section of the README.
- **Test (unit):** personal key first, otherwise grinrip's; test button with grinrip's key accepted or refused; "About" tab with the TMDb logo and notice.
- **Test (manual):** a rip with an empty `api_key`, the film found on TMDb.

### Step 26 octies: complete rip of a series DVD, with the network copy

No series DVD has been ripped completely yet: only `PATH_OFTHE_DRAGON_SCN` (two titles of 43 and 47 min), on 2026-12-07, in short excerpts, without the network copy, before the subtitles read from the DVD, the TMDb naming and the preparation window. Today, TMDb finds nothing for it (query "path ofthe dragon scn"): the episode rule applies and both titles are kept.

- **Test (manual):** complete rip of a series DVD, copy to the network disk enabled. Check:
  1. the detection of the episodes and what the question announces;
  2. the names "Title (year) - E01", "- E02"…;
  3. the audio and subtitles of each episode, forced subtitles included;
  4. the progress by episode and the remaining time;
  5. the copy of all the episodes to the network disk, then the opening of the remote folder;
  6. if possible, a DVD whose volume name TMDb finds as a series, for the other branch of the film or series choice (step 26 sexies).
- **Risk to watch:** since step 26 sexies, a series DVD whose name TMDb finds as a film only rips the main title. The question announces it ("1 title" instead of "2 episodes"), but the choice cannot be changed in the window yet.

## Package and tests

### Step 27: test environment in containers (`tests/containers/`) ✅ 🕐 2026-12-09 17:38

- One container file per targeted distribution (Ubuntu 24.04 and 26.04, Linux Mint 22, Debian 13), with the dependencies planned for the package installed through `apt`, and a script that, in each one, runs the unit tests and `grinrip.py check` from the sources.
- The containers run on a remote test host, reached through the SSH alias `grinrip-test`, never named in the repository: the script copies the working tree there with `rsync` and launches Docker through `ssh`, from any development PC or from the test host itself (`GRINRIP_TEST_HOST=local`). Setup of the host and of the client PCs: [docs/testing.md](docs/testing.md). ✅ Test host ready (account `grinrip-test`, Docker), reachable from this development PC.
- The test host's system Docker runs other services and stores in a small `/var`, which the first builds filled: the tests use the rootless Docker of the `grinrip-test` account instead, whose images live in its home folder, apart from the host's services. Images built two at a time.
- Linux Mint has no official image: community image `linuxmintd/mint22-amd64` (updated in September 2026), or Ubuntu 24.04 with the Mint repository, to be decided.
- Choices: `libdvd-pkg` (recommended dependency, downloads libdvdcss) is not installed, and the script accepts it as the only missing dependency in `check`; `xvfb`, so that the GTK tests run; `gettext`, for the `msgfmt` comparison of `test_i18n`.
- Purpose: check on each distribution, before the package (step 28), that the tests pass and that every dependency exists under the expected name (`handbrake-cli`, `mkvtoolnix`, `libdvdread8` or its later version…), so that `debian/control` lists names already confirmed.
- **Test:** the script succeeds in the four containers.

Done:
- `tests/containers/`: a single `Containerfile`, parameterized by the base image listed in `distributions` (Mint: `linuxmintd/mint22.3-amd64`); its apt packages are read from `system/deps.py` by `apt_packages.py` (test: same list as `deps.py`), so a dependency added there is installed and checked in every image. `run.sh` on the client, `host.sh` on the test host (rootless Docker, two builds at a time), `in_container.sh` in each container (unit tests under `xvfb-run`, then `check`, where only libdvdcss may be missing).
- Result on 2026-12-09: 396 tests pass and `check` finds everything but libdvdcss on Ubuntu 24.04 (Python 3.12), Ubuntu 26.04 (3.14), Linux Mint 22.3 (3.12) and Debian 13 (3.13).
- Found: two tests of the default videos folder depended on the French `user-dirs.dirs` of the development PC (now a temporary home, plus tests of `videos_folder()`); the SVG loader of GdkPixbuf (`librsvg2-common`) is missing from minimal systems (icon); the real package of libdvdread is `libdvdread8t64` everywhere (`deps.py` changed).
- First build of the four images: about 30 minutes (downloads); then cached: a complete run takes about 15 seconds. A 404 of the Ubuntu security mirror can make a build fail: run it again later.

### Step 28: Debian package (`debian/`) ✅ 🕐 2026-12-09 17:55

- `debian/` folder: `control` (dependencies: `python3`, `python3-gi`, `gir1.2-gtk-3.0`, `librsvg2-common` (SVG loader of GdkPixbuf, for the icon; found missing at step 27), `handbrake-cli`, `mkvtoolnix`, `libdvdread8t64` (real name on the four distributions, found at step 27: `libdvdread8` is only a virtual name), `udisks2`, `eject`, `openssh-client`; recommended: `libdvd-pkg`, `rsync`), `rules`, `changelog`, `copyright`.
- Installation: program in `/usr/share/grinrip`, command `/usr/bin/grinrip`, menu entry and icon in `/usr/share`, service in `/usr/lib/systemd/user`, translations in `/usr/share/locale`.
- The package enables the service for every user (`systemctl --global enable`) and disables it when it is uninstalled.
- Removal of the `setup` command and of what only served it (`install.py`, `xfconf.py`, `volman.py`); grinrip creates the configuration file and the films folder on first use; `grinrip check` explains how to enable `libdvd-pkg`.
- Version number `1.0.0`.
- **Test:** `dpkg-buildpackage` produces `grinrip_1.0.0_all.deb`; `lintian` reports no error.

Done:
- License GPL-3.0-or-later (`LICENSE`, `debian/copyright`).
- `debian/`: native package (`3.0 (native)`), debhelper 13 with `dh-python`. The program goes to `/usr/share/grinrip` as is (no `setup.py`, `debian/grinrip.install`), `/usr/bin/grinrip` is a link to `grinrip.py`, whose shebang `dh_python3` sets to `/usr/bin/python3` (byte-compiled at installation). Built by `debian/rules` in `debian/build`: the `.mo` files (`msgfmt`) and the menu entry, translated into every `po/*.po` (`tools/menu-entry.py`, `system/desktop.py`). The user service is `debian/grinrip.user.service`, a link to `data/grinrip.service`: `dh_installsystemduser` enables it for every user (`deb-systemd-helper --user enable`) and disables it on purge. The tests do not run during the build (GTK, external tools): they run in the containers.
- `Depends` lists `libdvdread8t64 | libdvdread8` (the latter for older systems) and `librsvg2-common`; `tests/test_package.py` checks that every package of `deps.py` is in `Depends` or `Recommends` and that the changelog version is `__version__` (now `1.0.0`).
- `setup` removed with `install.py`, `xfconf.py`, `volman.py`; `desktop.py` keeps the editor launch. The configuration file is created when `grinrip watch` starts (first login after the installation); the films folder already was at the first rip. PCs set up with `setup` run `setup --undo` from v0.9.0 (README).
- Built in the Debian 13 container: `lintian --pedantic` gives no error, one warning (`no-manual-page` for `/usr/bin/grinrip`) and two notes (`desktop-entry-lacks-keywords-entry`, `repeated-path-segment` for `/usr/share/grinrip/grinrip/`).
- The service also starts right away in the graphical sessions open at installation, without a new login: `data/user-sessions.sh` (installed in `/usr/share/grinrip`), called by `debian/grinrip.postinst` (`start` after the first installation, `restart` after an upgrade) and `debian/grinrip.prerm` (`stop` before the removal), acts on the systemd of each user with an x11 or wayland session (`systemctl --user --machine=<user>@`). It starts the service only where it is enabled and where the user's systemd knows the display (`DISPLAY` or `WAYLAND_DISPLAY`), and says so in apt's output, in the installing user's language (`eval_gettext`, catalog of grinrip; `gettext-base` added to `Depends`); otherwise "grinrip will start at the next login". Never fails the installation. Tested with fake `loginctl` and `systemctl` (`tests/test_user_sessions.py`); installed and removed in the Debian 13 container (no session: the fallback message). To check in real sessions at steps 30 and 31, Xfce included.

### Step 29: package in the containers ✅ 🕐 2026-12-09 19:26

- The script of step 27 also builds the package in each container, checks it with `lintian`, installs it with `apt install ./grinrip_*.deb` (dependencies resolved by `apt`, in a container without them) and runs `grinrip check` and the unit tests.
- **Test:** the script succeeds in the four containers.

Done:
- `tests/containers/run.sh [--sources|--package] [distributions]`: phase `sources` (step 27) and phase `package`. Images of the `Containerfile`: `sources` and `clean` (the bare distribution) for each distribution, `build` for Debian 13.
- The package is built once, on Debian 13 (`package_build.sh`), not in each container: one `.deb` for all, as published; built on Debian it is compressed with xz, which every dpkg reads (Ubuntu's `dpkg-deb` uses zstd). Found on the way: Ubuntu's lintian rejects the `unstable` distribution of the `.changes` file (only the `.deb` is checked now), and `tar` of Ubuntu 26.04 fails on the test host's kernel 5.4 ("Function not implemented"), a limit of the test host, not of the package.
- In each `clean` image, `package_install.sh`: `apt install ./grinrip_1.0.0_all.deb` with its recommendations, user service enabled for every user, then the test tools, the unit tests and `grinrip check` on the installed code (`GRINRIP_CODE=/usr/share/grinrip` in `tests/__init__.py`). Found: the Ubuntu and Mint images leave out the `.mo` files (dpkg excludes of minimized images), so the French translation of the installed package failed; the `clean` image drops these excludes, as on a desktop system.
- Result on 2026-12-09: on Ubuntu 24.04 and 26.04, Linux Mint 22.3 and Debian 13, the package installs, 403 tests pass on the installed code, `check` finds everything but libdvdcss. lintian: no error, one warning (no manual page).
- The phases of a distribution start as soon as its images are ready (`images.sh` builds them in the background). Cached, a complete run takes about 11 minutes (apt installs hundreds of packages in each bare distribution), `--sources` about 15 seconds. apt retries for a while when name resolution fails (seen once on the test host).

### Step 30: validation on the development PC

- On the development PC: `python3 src/grinrip.py setup --undo` from v0.9.0 (`git checkout v0.9.0`; former thunar-volman setting and menu entry removed), `tools/install-user-service.sh --remove` if the service was installed from the sources, then installation of the package.
- Complete rips of real DVDs, including those of step 13 still to do: Deadpool (forced subtitles in a dedicated track, to check while watching), protected DVDs, series DVDs.
- **Test:** the installed package rips real DVDs end to end on the development PC.

### Step 31: desktop VMs (other PC, under Linux)

- KVM/QEMU and libvirt on the test PC; one VM per targeted distribution and desktop pair (Ubuntu GNOME; Mint Cinnamon, Xfce and MATE; LMDE Cinnamon; Debian GNOME and KDE Plasma), with a snapshot of the clean installation.
- Test DVD as an ISO image, without protection: made from a `VIDEO_TS` folder (with, if possible, a foreign audio track and forced subtitles, to test the search).
- Script that reverts to the snapshot, installs the package, inserts the virtual DVD (`virsh change-media`) and takes a screenshot (`virsh screenshot`).
- Checklist per VM: automatic launch, rip question and notification (rip question hidden by another window, under Wayland), encoding, opening of the folder, configuration editor and network disk chooser, translation.
- Defects found are fixed on `develop`, then checked again on the development PC (step 30) and in the VM concerned.
- **Test:** the checklist is filled in for the seven VMs.

Done so far (2026-12-11):
- `tests/vms/`: VMs on the test host, libvirt session mode, disks on the SSD of the test host (installer images on another disk), disk writes limited to 40 MB/s against the SSD's overheating; unattended installations (Debian preseed, Ubuntu autoinstall, Mint ubiquity preseed), snapshot `clean`; test DVD built in a container (`make_test_dvd.sh`); test scenario driven through the QEMU guest agent (`scenario.sh`, `guest.py`); `status` command. See testing.md, "Running the desktop VM tests"; checklist in `docs/vm-checklist.md`.
- Ubuntu 24.04 GNOME and Debian 13 KDE: installed without a click; the scenario passes (package installed by apt, service active, grinrip started by the DVD, rip with no answer, film with both audio tracks and both subtitle tracks, DVD ejected, folder opened). The preparation window is too brief on the unprotected test DVD to appear in the screenshots: checked by hand.
- Mint: ubiquity ignores `ubiquity/success_command`; the guest agent is added to the disk after the installation with `virt-customize` (`finish_mint`; `run.sh finish` after an installation by hand, for LMDE).
- Found on Mint 22.3 Cinnamon: the X11 session does not start `graphical-session.target`, so grinrip's service would not have started at the next login after the installation. Fixed with an XDG autostart entry in the package; the scenario now restarts the VM after the installation, to test the next login.
- Observation and control from the development PC: screenshots, mouse clicks, keys and text typed in a VM (`run.sh shot|click|move|scroll|key|type`, through the QEMU monitor); VNC windows of the VMs (skills `grinrip-vm-vnc-*`); a wall of VM viewers on the test host's own screen, as many as it can run at a time (`wall.sh`); the tests also run as many VMs at a time as the host can (2 on the test host). `run.sh status` also shows the temperature of the VMs' disk.
- The seven VMs installed with their snapshot `clean`: Debian 13 KDE and GNOME, Ubuntu 24.04 GNOME, Mint 22.3 Cinnamon, Xfce and MATE unattended; LMDE 7 Cinnamon by hand (family `manual` in `machines`: `install` boots the installer, `finish` adds the guest agent and takes the snapshot).
- The scenario passes on the seven VMs (2026-12-11), two at a time on the test host: package installed, service active after the next login, one film with both audio tracks and both subtitle tracks, DVD ejected, folder opened. On Mint and LMDE (X11 sessions), `graphical-session.target` does not start: the XDG autostart entry starts the service there.
- Found and fixed on the way: on Mint MATE and Cinnamon, the DVD was sometimes ripped twice: the watcher mounted again the disc that `eject` had just unmounted, which closed the tray (see the watcher rule above). The scenario now fails if the DVD is ripped twice.
- Left: the checks by hand of the checklist (`docs/vm-checklist.md`) for the seven VMs.

### Step 32: behaviour on detection, by desktop ✅ 🕐 2026-12-12 02:12

Brief: [docs/detection-behaviour.md](docs/detection-behaviour.md). The first item comes first: its result may change the others, and the brief is updated with it.

1. **The Wayland defect, tested.** Does the rip question open behind another window under Wayland? ✅ 🕐 2026-12-12 00:55
   - Variant of the VM scenario, `run.sh front VM` (`tests/vms/front.sh`): after the package and a second login, the desktop's text editor (GNOME Text Editor, KWrite, Xed, Pluma, Mousepad) opened in front in tester's session (`systemd-run --user`) and clicked; text typed in it (`control.py type`) every 2 s while the DVD is inserted and until the question gets an answer; a screenshot every 6 s.
   - With and without the notification (`GRINRIP_NOTIFICATION=off`, for the tests only, removed with the notification at item 2).
   - Verdict for each VM, automatic: grinrip's log tells when the question is shown, when its window becomes active or inactive, and how it was answered; in front or behind, from the screenshots. The report gives the session type (`wayland` or `x11`).
   - VMs: Debian 13 GNOME, Ubuntu 24.04 GNOME, Debian 13 KDE (Wayland), Mint 22.3 Cinnamon (X11, control).
   - Result (brief): the defect does not occur. Under Wayland too, the question opens in front of the window in use and takes the keyboard focus, with or without the notification. Found instead: the user's typing goes into the question (stops the countdown, changes the file name); low priority, written in the brief.
   - Decision: the notification is removed.
   - Along the way, faster VM tests: snapshot "desktop" with the memory (`run.sh desktop`), no GRUB menu delay, no update window on Ubuntu, shorter waits at the end of the scenario, a 10 s question in the test VMs; the seven VMs pass in 11 minutes.
2. **Notification removed** (`ui/notification.py` and its tests, the switch of the VM tests, the "Rip" message); the question window alone on every desktop; the VM checklist checks it with `run.sh front`; passed on Debian 13 GNOME and KDE (Wayland): question in front, active, no notification. ✅ 🕐 2026-12-12 01:03
3. **The file manager's own window on insertion** (Nemo on Mint Cinnamon and LMDE, Caja on Mint MATE) ✅ 🕐 2026-12-12 01:34
   - In the VMs: the window is driven by the media handling settings (`org.cinnamon.desktop.media-handling`, `org.mate.media-handling`; GNOME has the same, automatic start off by default); KDE and Xfce have their own mechanisms, without a window on insertion (brief).
   - Grinrip declared for `x-content/video-dvd`: the entry `grinrip-rip.desktop`, "Rip with grinrip" (`grinrip rip --from-desktop %f`), written with the menu entry by `tools/menu-entry.py` and installed by the package; unit tests of the entry.
   - Decision, for a rip without the user: the service still asks, with its countdown, when the window shows; it holds back only when the desktop starts grinrip itself ("Always do this" with grinrip), read at each DVD (`system/autorun.py`, `system/autorun_settings.py`); unit tests of the rule and of the watcher.
   - "… is not a video DVD: there is nothing to rip." when grinrip is started from the desktop on another disc (translated, tested); the memories of a DVD just ripped or refused still apply (`disc/remembered.py`).
   - VM checks: `run.sh test` on Mint Cinnamon, Mint MATE and LMDE (window shown, rip without anybody, window closed by the ejection); `run.sh always` (`tests/vms/always.sh`) on the same three: one rip, started by the desktop.
4. **Menu and configuration editor:** ✅ 🕐 2026-12-12 02:12 the menu entry moves to `AudioVideo` (Multimedia), with its test; the settings that depend on the desktop greyed out where they do not apply (item 3 added none: nothing to grey out today).
5. **End:** ✅ 🕐 2026-12-12 02:12 the VM checklist (`docs/vm-checklist.md`) gets the new checks (21 to 23); the seven VMs pass the scenario again (`run.sh test`, from the snapshot `desktop` completed with grinrip's dependencies: 14 minutes, package included), and `run.sh always` the three VMs of Nemo and Caja.

- **Test:** the result of item 1 is written in the brief; unit tests and the VM scenario cover items 2 to 4 on the seven VMs.

### Step 33: release

- Merge of `develop` into `main`, git tag `v1.0.0` and publication of the `.deb` file for download.
- **Test:** steps 29 (containers), 30 (development PC), 31 (VMs) and 32 (behaviour on detection) are validated with the version 1.0.0 package, before its release.
