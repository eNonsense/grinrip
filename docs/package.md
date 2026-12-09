# Packaging project

This brief adds new goals to the original project (see [poc-design.md](poc-design.md)): grinrip should become a package that can be installed on Debian-based distributions.

## Overview

The work has three parts, plus their test environments:
1. Refactor the code and internationalize it (i18n).
2. Package grinrip as a `.deb`.
3. Make grinrip work on more systems than Linux Mint with Xfce.

## 1. Code refactoring and i18n

### Code quality

- Organize the modules into packages, one per domain.
- Use dependency injection to reduce the coupling between the code and external tools and libraries.

### Internationalization

- Write code comments in English.
- Write the README and the other manuals in English.
- Translate the messages shown by the application (i18n), with gettext: English is the reference language in the code, and a complete French translation is provided. The language follows the system's. Other languages can be added later without changing the code.

## 2. Debian packaging

Build a `.deb` package that installs grinrip and its dependencies.

- The package is published as a downloadable `.deb` file, installed with `apt install ./grinrip.deb`. There is no APT repository for now.
- The `setup` command is removed (with `setup --undo`): the package does its work. apt installs the dependencies; the package installs the menu entry and the icon system-wide (`/usr/share`) and enables the automatic launch (see "Automatic launch"); grinrip creates the configuration file and the destination folder on first use. `grinrip check` stays, to diagnose an installation.
- On a PC set up with `setup` before version 1, run `python3 src/grinrip.py setup --undo` once from version 0.9.0 (`git checkout v0.9.0`) before installing the package: it restores the former thunar-volman setting and removes the menu entry installed in `~/.local/share`.
- The configuration file is created with its default values when the user service first starts (`grinrip watch`, at the first login after the installation); the films folder, at the first rip.
- libdvdcss, needed to read protected DVDs, cannot be a hard dependency: it comes through `libdvd-pkg` (Debian contrib), which is a recommended dependency. `grinrip check` explains how to enable it.
- Subtitles: the distributions build HandBrake against the system FFmpeg, without the patch HandBrake applies to its own copy ("dvdsubdec: use pts of initial packet"); DVD subtitles then lose their timestamps (placed 3 s after the previous one). Not fixed in any Debian version (1.6 to 1.11) nor in FFmpeg. Flatpak builds of HandBrake are ruled out: grinrip must work with the distribution packages. grinrip therefore reads the subtitles from the DVD itself and muxes them with `mkvmerge`: dependencies `mkvtoolnix` and `libdvdread8t64` (already pulled in by `handbrake-cli`, called through Python's `ctypes`). See "Sous-titres lus sur le DVD" in the brief.

## 3. Broader compatibility

Targets are in two tiers:
- **Supported:** grinrip is tested on these distributions and desktops before each release.
- **Best effort:** grinrip should work there too, but is not tested systematically; reported problems are fixed when possible.

### Distributions

Most Debian-based distributions are built on Ubuntu LTS or Debian stable: a package that works on these two covers nearly all of them.

Supported:

| Distribution | Versions | Based on |
|---|---|---|
| Ubuntu | 24.04 LTS, 26.04 LTS | Debian |
| Linux Mint | 22.x, and LMDE 7 (the edition built directly on Debian) | Ubuntu LTS |
| Debian | 13 "Trixie" (stable) | — |

Best effort: the official Ubuntu flavours (Kubuntu, Xubuntu, Lubuntu, Ubuntu MATE, Ubuntu Budgie), Pop!_OS, Zorin OS, MX Linux, elementary OS, KDE neon.

Out of scope: Kali (a security distribution, not meant for multimedia use), Raspberry Pi OS (rarely fitted with a DVD drive), deepin (no longer based on Debian since version 23).

### Desktop environments

Supported:

| Desktop | Found on | Graphical library |
|---|---|---|
| GNOME | Ubuntu, Debian (default), Zorin OS | GTK 4 (GTK 3 usually installed too) |
| Cinnamon | Linux Mint (main edition) | GTK 3 |
| Xfce | Linux Mint Xfce, Xubuntu, MX Linux, Debian | GTK 3 |
| KDE Plasma | Kubuntu, KDE neon, Debian | Qt 6 |
| MATE | Linux Mint MATE, Ubuntu MATE, Debian | GTK 3 |

Best effort: COSMIC (Pop!_OS; its own toolkit, iced, but it displays GTK and Qt applications), LXQt (Lubuntu; Qt 6), Budgie (Ubuntu Budgie; GTK 3), Pantheon (elementary OS; GTK 4).

GNOME, KDE Plasma and COSMIC run on Wayland by default. Some window behaviours differ there and must be checked (see "Rip question under Wayland").

### File manager integration

Two features depended on Thunar, the Xfce file manager, in the proof of concept; step 25 made them follow the desktop:
- **Network disk chooser** (configuration editor, network copy tab): it offers the SFTP disks that are mounted or bookmarked, to pre-fill the copy settings. It reads the GTK bookmarks (`~/.config/gtk-3.0/bookmarks`) and the GVFS mounts. These are shared by the file managers of GNOME (Files), Cinnamon (Nemo), MATE (Caja) and Xfce (Thunar), so only the wording ("Thunar") is too narrow there. KDE's Dolphin keeps its own places (`~/.local/share/user-places.xbel`) and mounts remote folders through KIO, which GVFS does not see: these must be read too. The chooser also offers the hosts declared in `~/.ssh/config`: this source is the same on every desktop, and these hosts are exactly the ones set up for a key-based copy (the folder is left to fill in).
- **Opening the films folder** at the end of a rip: grinrip started Thunar directly. It now opens the file manager of the current desktop (`XDG_CURRENT_DESKTOP`), or else the default application for folders if it is a file manager (`FileManager` category of its .desktop file). `xdg-open` cannot be trusted blindly: on the development PC, it handed folders to the disk usage analyzer, and code editors also declare that they open folders.
- Not done: the remote folders mounted by KIO (Dolphin), which only KDE tools see; Dolphin's places and the SSH hosts already cover the servers a KDE user has set up.

| File manager | Desktop | Bookmarks | Mounted remote folders |
|---|---|---|---|
| Thunar | Xfce | `~/.config/gtk-3.0/bookmarks` | GVFS |
| Files (Nautilus) | GNOME | same | GVFS |
| Nemo | Cinnamon | same | GVFS |
| Caja | MATE | same | GVFS |
| Dolphin | KDE Plasma | `~/.local/share/user-places.xbel` | KIO |

### Automatic launch

The proof of concept was started by thunar-volman, which only exists under Xfce. Since step 24, grinrip is started by a small systemd user service (`grinrip watch`) that watches DVD insertions through udisks (D-Bus), mounts the disc if the desktop does not, and launches grinrip in the user's session. The same mechanism works on every desktop, Xfce included, so thunar-volman is no longer needed. The service starts with `graphical-session.target`, which GNOME and KDE start, and with an XDG autostart entry (`/etc/xdg/autostart/grinrip.desktop`, `systemctl --user start grinrip.service`): the X11 desktops of Linux Mint do not start that target (seen under Cinnamon at step 31), but every desktop follows the autostart entries; where the target already started it, the second start does nothing.

The package enables this service for every user (`systemctl --global enable`): grinrip works from the next login, with no setup, and starts right away in the graphical sessions already open, when their systemd knows the display (`data/user-sessions.sh`, run by the package scripts). Each user can disable it.

### Graphical toolkits

GTK is not available or not the norm on every desktop. Survey the popular alternatives and decide which ones to support.

Survey (from memory, to be confirmed in the test environments):

| Distribution and desktop | GTK 3 | GTK 4 | Qt 6 | PyGObject with GTK 3 |
|---|---|---|---|---|
| Linux Mint (Cinnamon, Xfce, MATE) | yes | yes | no | yes (Mint's own tools use it) |
| Ubuntu (GNOME) | yes | yes | no | yes |
| Debian 13 GNOME | yes | yes | no | probably |
| Debian 13 KDE Plasma, Kubuntu | yes (Firefox, Breeze-GTK theme) | partly | yes | no |

Since grinrip is a `.deb` package, apt installs whatever is missing: the question is the look and the footprint, not whether it works.

Decision: **GTK 3 alone.**
- The current interface is kept: it is already written and tested.
- Under KDE Plasma, the Breeze-GTK theme, installed by default, gives GTK windows the KDE look. Only `python3-gi` and `gir1.2-gtk-3.0` are missing there: a few MB.
- GTK 3 only receives fixes now. It is still in Debian 13 and Ubuntu 26.04 and will stay for years, but a move to GTK 4 will be needed one day. The interface is therefore isolated behind dependency injection (see "Code quality"), so that this move only touches the window code.
- Outside GNOME (KDE Plasma, Xfce, Cinnamon, MATE), the windows use the system's regular title bar instead of the GTK-drawn header bar, which looks like GNOME.

Rejected: GTK 4 (rewrite of every window, weaker integration under KDE, no "always on top" at all), GTK 3 plus Qt 6 (two interfaces to write, test and translate for a single desktop), Tk (dated look, runs through XWayland).

### Rip question under Wayland

Under X11, the rip question asks to stay above the other windows, so that it is seen when a DVD is inserted. Under Wayland, this is impossible for any application: the standard Wayland window protocol has no such request, and only the desktop decides the window order. GTK and Qt are in the same position, so this problem does not weigh in the choice of a toolkit.

Workarounds, whatever the toolkit:

| Workaround | GNOME | KDE Plasma | Drawback |
|---|---|---|---|
| "Layer shell" extension (gtk-layer-shell, LayerShellQt): the window becomes a kind of panel, always on top | no (GNOME refuses this protocol) | yes | does not cover GNOME, Ubuntu's desktop |
| Force X11 mode through XWayland (`GDK_BACKEND=x11`, `QT_QPA_PLATFORM=xcb`): "always on top" works again | yes | yes | blurry on high-resolution screens; relies on XWayland, which desktops maintain but no longer develop |
| Desktop notification with "Rip" and "Ignore" buttons | yes | yes | a notification, not a window; GNOME soon moves it to the notification list |
| Attention request (xdg-activation) | shows "grinrip is ready" | raises or flags the window | does not guarantee the question is seen |

Chosen approach: the question opens as a normal window, together with a desktop notification under Wayland only (under X11 the window stays above the others, a notification would repeat it). If the window is hidden, the notification points to it, and its buttons answer without it. The 30-second countdown still applies: without an answer, the rip starts, as today.

xfce4-notifyd (Xfce) takes a click on a button for a click on the body of the notification when the notification also offers a body action: it then sends only the body action, and the answer is lost. With this server, the body action is left out.

## 4. Test environments

Tests are organized in four layers, each with the lightest tool that can do the job:

1. **Unit tests** (already in place): the logic, without system or DVD.
2. **Containers** (podman or docker), one per supported distribution (Ubuntu 24.04 and 26.04, Linux Mint, Debian 13): build the package, check it with `lintian`, install it, resolve its dependencies, run `grinrip check`. Fast and automatable, but no desktop and no DVD drive. They run on a remote test host, launched from any development PC (see [testing.md](testing.md)).
3. **Desktop virtual machines**, one per supported distribution and desktop pair (about seven: Ubuntu GNOME; Linux Mint Cinnamon, Xfce and MATE; LMDE Cinnamon; Debian GNOME and KDE Plasma):
   - KVM/QEMU with libvirt (virt-manager), on a separate, more powerful Linux PC: the development PC (2 cores, 3.3 GB of memory) cannot host them. Allow 2 to 4 GB of memory and 20 to 25 GB of disk per VM, one or two running at a time.
   - No physical drive is needed: an ISO image of a DVD (unprotected, or built from a `VIDEO_TS` folder) goes into the virtual drive, and `virsh change-media` simulates its insertion. This tests the whole chain: user service, rip question, windows under Wayland, file manager.
   - Snapshots restore a clean installation before each test; `virsh screenshot` captures the screen.
4. **The development PC, with real DVDs**: protected DVDs (CSS, fake titles, discs reloaded by the drive) and the real drive, under Linux Mint Xfce only.
