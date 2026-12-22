# Behaviour when a DVD is detected

Some behaviours differ from one desktop environment to another. Observations below come from the step 31 VMs (screenshots taken right after the insertion of the test DVD, 2026-12-11).

On every desktop, grinrip shows two windows in turn: the preparation window ("Preparing the DVD …", from the scan to the TMDb search, with an "Ignore" button, step 26 quinquies), then the rip question with its countdown. "Ignore" counts as a "No": the same DVD is not offered again for 10 minutes. The tests below are about the question.

## Notification

Until step 32, grinrip sent a system notification with the rip question, under Wayland only, with "Rip" and "Ignore" buttons. It was introduced to work around a supposed Wayland defect: no application can keep its window above the others, so the question window might open behind another window. Under X11 it was not sent, since it would repeat the question.

Tested on 2026-12-11 (`tests/vms/run.sh front`, step 32 of PLAN.md): the desktop's text editor in front with the keyboard focus, text typed in it every 2 s while the DVD is inserted and until the question gets an answer; grinrip's log tells whether the question window becomes active.

| VM | Session | Notification | Question |
|---|---|---|---|
| Debian 13 GNOME | Wayland | on, off | in front, active |
| Ubuntu 24.04 GNOME | Wayland | on, off | in front, active |
| Debian 13 KDE | Wayland | on, off | in front, active |
| Mint 22.3 Cinnamon | X11 | (none) | in front, active |

The supposed defect does not occur: under Wayland too, the question opens in front of the window in use and takes the keyboard focus, with or without the notification (which only brings the window forward when its body is clicked). The notification is therefore not needed to see the question.

Found instead, in the four VMs: the user's typing goes into the question. It stops the countdown and changes the file name (Mint: replaces the proposed name, which is selected; GNOME and KDE: added to it, or replaces it). Nothing is lost: the drop-down list still offers the TMDb name and the volume name, and nothing starts without the user, since typing stops the countdown. Only two keys typed by accident matter: Enter starts the rip under the typed text (the file can be renamed afterwards), and Escape answers "No", after which the same DVD is not offered again for 10 minutes (refusals.py).

Decision (2026-12-12): the notification is removed (step 32, item 2). The question window is shown alone, on every desktop.

- Low priority, not done yet: ignore the keyboard for about a second after the question opens, so that typing meant for another window cannot answer it by accident (the same protection as Firefox's confirmation windows).

## Choice offered by the system on insertion

On some desktops, the file manager opens its own window when a video DVD is inserted, to ask the user which application to start: Nemo on Mint Cinnamon and LMDE, Caja on Mint MATE, with "Eject", "Cancel" and "OK" buttons and an "Always do this" box. Not seen on GNOME, KDE or Xfce.

What drives it (read in the VMs, 2026-12-12): the media handling settings of the desktop, in `org.cinnamon.desktop.media-handling` (Cinnamon) or `org.mate.media-handling` (MATE). With `autorun-never` false (the default there), a content type in none of the lists `autorun-x-content-start-app`, `-ignore` and `-open-folder` gets the window; in `start-app`, the desktop starts the default application of the type (`x-content/video-dvd`: Celluloid on Mint) without a window. "Always do this" adds the type to the list of the action chosen, and the application chosen becomes the default one. GNOME has the same settings (`org.gnome.desktop.media-handling`), with `autorun-never` true by default: nothing is shown. KDE offers actions in its device notifier (`/usr/share/solid/actions`), only when the user opens it; Xfce has thunar-volman (`autoplay-video-cds`: `vlc /dev/sr0` on Mint, VLC not installed). The window does not show for a DVD inserted in the first seconds after the session opens.

Grinrip's first aim is to rip without the user: insert a DVD, walk away, the film is ripped. Decisions (step 32, item 3):

- Grinrip declares itself as an application for video DVDs: the desktop entry `grinrip-rip.desktop`, "Rip with grinrip", not shown in the menus (`MimeType=x-content/video-dvd`, `Exec=grinrip rip --from-desktop %f`). It appears in the list of the window, after Celluloid (Caja shows Celluloid first). The desktop gives it the mount point.
- When the window shows, grinrip still shows its preparation window, then asks its own question, above it, with its countdown: without anybody at the screen, the rip starts. "Rip with grinrip" chosen in the window meanwhile starts nothing more (one rip at a time). The window closes when the DVD is ejected.
- The user service holds back only when the desktop starts grinrip itself ("Always do this" with "Rip with grinrip": video DVDs in `start-app`, `grinrip-rip.desktop` their default application), so that there is one question: the one of the grinrip that the desktop started, the usual question with its countdown (`system/autorun.py`, read at each DVD). Another application started by the desktop (Celluloid) does not stop the service.
- Started from the desktop, grinrip shows "… is not a video DVD: there is nothing to rip." when the disc is not a video DVD, instead of stopping silently. It still remembers a DVD that was just ripped or refused, since the desktop starts it again when it mounts the DVD again.
- Checked in the VMs: the scenario without anybody (`run.sh test`) on Mint Cinnamon, Mint MATE and LMDE, the window shown; "Always do this" (`run.sh always`) on the same three, one rip, started by the desktop.

## Configuration

The configuration editor is in the menu under Multimedia, next to the video players: its entry, "Grinrip – Configuration", has `Categories=AudioVideo;Video;` (`system/desktop.py`, step 32, item 4); until then it was under Settings.

Adapt the editor if needed: a setting that only makes sense with some desktops is disabled (greyed out) when it does not apply to the system. None of the current settings depends on the desktop; this applies to new ones. Item 3 of step 32 added none: the system window does not replace grinrip's question, so the question delay (`dialog_timeout`) applies everywhere.
