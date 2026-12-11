# Behaviour when a DVD is detected

Some behaviours differ from one desktop environment to another. Observations below come from the step 31 VMs (screenshots taken right after the insertion of the test DVD, 2026-12-11).

## Notification

Grinrip sends a system notification with the rip question when a DVD is inserted. It was introduced to work around a supposed Wayland defect: no application can keep its window above the others, so the question window might open behind another window.

Already in place: the notification is only sent under Wayland (`ui/notification.py`, `is_wanted`); under X11 it is not sent, since it would repeat the question. In the VMs it appears on Debian 13 GNOME, Ubuntu 24.04 GNOME and Debian 13 KDE (Wayland sessions), and not on the three Mint VMs or LMDE (X11 sessions).

Tested on 2026-12-11 (`tests/vms/run.sh front`, step 32 of PLAN.md): the desktop's text editor in front with the keyboard focus, text typed in it every 2 s while the DVD is inserted and until the question gets an answer; grinrip's log tells whether the question window becomes active.

| VM | Session | Notification | Question |
|---|---|---|---|
| Debian 13 GNOME | Wayland | on, off | in front, active |
| Ubuntu 24.04 GNOME | Wayland | on, off | in front, active |
| Debian 13 KDE | Wayland | on, off | in front, active |
| Mint 22.3 Cinnamon | X11 | (none) | in front, active |

The supposed defect does not occur: under Wayland too, the question opens in front of the window in use and takes the keyboard focus, with or without the notification (which only brings the window forward when its body is clicked). The notification is therefore not needed to see the question.

Found instead, in the four VMs: the user's typing goes into the question. It stops the countdown and changes the file name (Mint: replaces the proposed name, which is selected; GNOME and KDE: added to it, or replaces it). Nothing is lost: the drop-down list still offers the TMDb name and the volume name, and nothing starts without the user, since typing stops the countdown. Only two keys typed by accident matter: Enter starts the rip under the typed text (the file can be renamed afterwards), and Escape answers "No", after which the same DVD is not offered again for 10 minutes (refusals.py).

- Decide whether to keep the notification (a second way to answer, also seen when the question is covered later) or to remove it.
- Low priority: ignore the keyboard for about a second after the question opens, so that typing meant for another window cannot answer it by accident (the same protection as Firefox's confirmation windows).

## Choice offered by the system on insertion

On some desktops, the file manager opens its own window when a DVD is inserted, to ask the user what to do: Nemo on Mint Cinnamon and LMDE, Caja on Mint MATE, both with "Eject", "Cancel" and "OK" buttons. Not seen on GNOME, KDE or Xfce. Today the grinrip question opens above that window.

In that case, grinrip should send neither a notification nor an immediate question, and fit into the existing mechanism instead: "Rip with grinrip" offered in the list of actions of that window.

- Grinrip declares itself as an application for video DVDs (`x-content/video-dvd`) to appear in that list. An application cannot choose its place in the list: being first is not guaranteed, but the user can make it the default action.
- The user service must know whether the desktop shows that window, to hold back its own question: a setting of the desktop ("ask what to do"), read differently for Cinnamon and MATE.
- "Rip with grinrip" runs grinrip in full. If the check finds no video DVD to rip, show a message before quitting. That message does not exist yet: today grinrip stops silently, with a line in its log. It is only needed when the user starts grinrip: the service only starts it for a video DVD.

## Configuration

The configuration editor must be in the menu, under Multimedia. Today its entry, "Grinrip – Configuration", is under Settings (`Categories=Settings` in `system/desktop.py`): the category becomes `AudioVideo`, which the menus show as Multimedia.

Adapt the editor if needed: a setting that only makes sense with some desktops is disabled (greyed out) when it does not apply to the system. None of the current settings depends on the desktop; this applies to new ones. For example, the question delay (`dialog_timeout`) would no longer apply where the system window replaces the question.
