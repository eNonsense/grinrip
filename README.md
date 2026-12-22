# Grinrip

Automatic video DVD ripping on Linux, with HandBrakeCLI.

Insert a DVD: grinrip offers to rip it, encodes the film to MKV with the right audio and subtitle tracks, ejects the disc, then copies the file to a network disk if you asked for it.

## How it works

1. **DVD insertion.** A user service (`grinrip watch`), started with the desktop session, sees the disc through udisks, mounts it if the desktop does not, and starts grinrip. An audio CD or a data disc is ignored, and so is a disc already in the drive when the session opens.
2. **Rip question.** While grinrip reads the disc and looks the film up (a minute or more for some DVDs), a "Preparing the DVD" window shows a turning disc and the step in progress; its "Ignore" button gives up this DVD. Then a window asks "Do you want to rip it?", with a countdown and the proposed file name: a drop-down list offers the TMDb name and the DVD name, and any other name can be typed (this stops the countdown). With no answer after 30 seconds, the rip starts; "No" (or "Ignore") stops everything.
3. **Choice of titles.** Only the main film is ripped. A series DVD (at least two titles of 20 minutes or more) is ripped in full, one file per episode, unless TMDb finds a film under the DVD's name: long extras are then not taken for episodes.
4. **Film and original language.** Before the question, the film is looked up on TMDb from the DVD name: its title in your language and its year name the file, its original language chooses the tracks. grinrip ships its own TMDb key, so this works without any setup. Without a match, the file takes the DVD name and the original language is worked out from the disc's tracks.
5. **Tracks kept.**
   - Audio: the original language first (default track), then the dubbing language (French by default), or English when the disc has no dubbing track. One track per language, the first on the disc. Commentaries and audio description are excluded.
   - Subtitles: the chosen languages, subtitles for the deaf and hard of hearing (SDH), and one forced subtitles track for each audio language. The original-language one is shown automatically for passages in a foreign language. A disc with no subtitles in the chosen languages keeps its track of undeclared language, if it has one. Details: [docs/track-selection.md](docs/track-selection.md).
6. **Encoding.** A window shows the progress and the time remaining; "Cancel" stops the encoding and deletes the file in progress. The file is named `Title (year).mkv`, or `Title (year) - E01.mkv`, `- E02`… for a series.
7. **End.** The DVD is ejected, then the film is copied to the network disk if copying is enabled. The local file is always kept. The films folder then opens in the desktop's file manager (setting `open_destination`): the network disk's folder after a successful copy, otherwise the local folder.

An unreachable network disk never stops a rip: if the copy fails at the end, a message gives the cause, says where the film is kept on the local disk, and its "Edit configuration" button opens the configuration editor.

If an error occurs, the DVD is ejected and a window shows the cause and the log to read: `~/.cache/grinrip/grinrip.log`.

## Languages

grinrip speaks English and French: its windows, messages, configuration file comments and the track names written into the films follow the language of the system (`LANGUAGE`, `LANG`). For example, `LANGUAGE=en python3 src/grinrip.py check` shows the English messages on a French system.

## Installation

Supported systems: Ubuntu 24.04 and 26.04, Linux Mint 22, Debian 13, with GNOME, Cinnamon, Xfce, KDE Plasma or MATE.

```bash
sudo apt install ./grinrip_1.0.0_all.deb   # installs grinrip and its dependencies
```

grinrip starts right away in the open desktop sessions (apt says "grinrip started for <user>"), and by itself at each login: insert a video DVD. If apt says "grinrip will start at the next login" instead, log out and in again. The settings are in the applications menu ("Grinrip – Configuration"); the configuration file `~/.grinrip_config` is created at the first login.

Reading protected (commercial) DVDs needs libdvdcss, which distributions cannot ship ready-made: the `libdvd-pkg` package (recommended, in Debian's `contrib` section) downloads and builds it. If `grinrip check` reports it missing:

```bash
sudo apt install libdvd-pkg
sudo dpkg-reconfigure libdvd-pkg
```

`grinrip check` checks the dependencies and the configuration. The user service's log: `journalctl --user -u grinrip`. To stop grinrip from starting by itself for your account: `systemctl --user disable grinrip`.

### Building the package

```bash
sudo apt install build-essential debhelper dh-python gettext
dpkg-buildpackage -us -uc -b   # gives ../grinrip_1.0.0_all.deb
```

### From the sources, without the package

For development: `python3 src/grinrip.py <command>`, Python 3.12 or later, the dependencies listed by `python3 src/grinrip.py check`. `tools/install-user-service.sh` installs the user service from the sources (`--remove` removes it).

A PC set up with the `setup` command of version 0 had thunar-volman start grinrip, and has a menu entry in `~/.local/share`: remove both once, from version 0.9.0, before installing the package, otherwise grinrip starts twice:

```bash
git checkout v0.9.0 && python3 src/grinrip.py setup --undo && git checkout -
```

## Commands

| Command | Purpose |
|---|---|
| `grinrip check` | Check the dependencies and the configuration. |
| `grinrip config` | Edit the configuration in a window. |
| `grinrip watch` | Wait for video DVDs and start `rip` for each one (this is what the user service runs). |
| `grinrip rip <mount point>` | Rip the mounted DVD. |
| `grinrip rip <mount point> --extrait 60` | Encode only the first 60 seconds of each title, as a test. |
| `grinrip scan <mount point>` | Show the DVD's titles and tracks, without encoding anything. |

All of them accept `--config FILE` to use a file other than `~/.grinrip_config`. From the sources, replace `grinrip` with `python3 src/grinrip.py`.

## Configuration

The configuration is edited in the "Grinrip – Configuration" window: from the applications menu (Multimedia), with the `grinrip config` command, or with the "Edit configuration" button of a configuration error message. Only the changed lines change in the file, after a `.bak` backup copy.

The `~/.grinrip_config` file (INI format) is created at the first login after the installation, with its default values and comments. It is never overwritten. A deleted setting goes back to its default value; an unknown setting, for example a typo, causes a clear error.

| Section | Setting | Default | Purpose |
|---|---|---|---|
| `[general]` | `destination` | `grinrip` in your videos folder (`~/Videos/grinrip`, `~/Vidéos/grinrip` in French…) | Folder for the ripped films. |
| | `dialog_timeout` | `30` | Time allowed for the rip question, in seconds. |
| | `episode_min_minutes` | `20` | Minimum length of a series episode. |
| | `open_destination` | `yes` | Open the films folder in the file manager at the end. |
| `[encoding]` | `preset` | `Fast 1080p30` | HandBrake preset. |
| | `encoder_preset` | `fast` | x264 speed: `veryfast` is faster but gives a bigger file. |
| `[audio]` | `dub_language` | `fr` | Dubbing language added after the original language. |
| | `fallback_language` | `en` | Language added if the DVD does not have the dubbing language. |
| `[subtitles]` | `languages` | `fr, en` | Subtitle languages kept, in order. |
| | `hearing_impaired` | `yes` | Keep the subtitles for the deaf and hard of hearing (SDH). |
| | `forced` | `yes` | Add the forced subtitles tracks. |
| `[tmdb]` | `api_key` | empty | Personal TMDb API key. Empty: grinrip's own key is used; a personal key is only needed if TMDb ever refuses it. |
| `[transfer]` | `enabled` | `no` | Copy the films to a network disk. |
| | `method` | `rsync` | `rsync`, `scp` or `sftp`. |
| | `host` | empty | Server: `user@server` or a name declared in `~/.ssh/config`. |
| | `port` | empty | SSH port; empty: the one from `~/.ssh/config`, otherwise 22. |
| | `remote_path` | empty | Destination folder on the server. |

### Copying to a network disk

Copying uses an SSH key, without a password: grinrip runs without a terminal and cannot type one. Create a key without a passphrase, install it on the server, then check that `sftp server_name` connects without asking for anything.

In the configuration editor, the "Network copy" tab offers the SFTP disks mounted or bookmarked in the file manager (GTK bookmarks, or Dolphin's places under KDE) and the hosts of `~/.ssh/config` to prefill these settings; for an SSH host, the folder is left to fill in.

Choose `method = sftp` if the server account accepts only SFTP. It is also the safest method: the film is sent under a temporary `.part` name, then renamed once complete.

```ini
[transfer]
enabled = yes
method = sftp
host = nas
remote_path = /films
```

## Development

The code is in `src/` (entry point `src/grinrip.py`, modules in `src/grinrip/`). To run the tests:

```bash
python3 -m unittest discover -s tests -t .
```

The messages are written in English in the code and translated in `po/fr.po`. After adding or changing a message, run `tools/update-po.sh` (needs the `gettext` package), translate the new entries, then run the tests: they check that every message is translated.

To go further: [docs/poc-design.md](docs/poc-design.md) (in French) describes the expected behaviour in detail, [docs/track-selection.md](docs/track-selection.md) draws the choice of the audio and subtitle tracks as flowcharts, [PLAN.md](PLAN.md) the development steps, and [CLAUDE.md](CLAUDE.md) the coding conventions.

## Credits

<img src="src/grinrip/ui/tmdb.svg" alt="TMDB" width="160">

The name, year and original language of the films come from [TMDB](https://www.themoviedb.org). This program uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB. The same notice, with the TMDB logo, is in the "About" tab of the configuration editor.
