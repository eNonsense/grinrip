# Behaviour when a DVD is detected

Some behaviours differ from one desktop environment to another. Observations below come from the step 31 VMs (screenshots taken right after the insertion of the test DVD, 2026-12-11).

## Notification

Grinrip sends a system notification with the rip question when a DVD is inserted. It was introduced to work around a supposed Wayland defect: no application can keep its window above the others, so the question window might open behind another window.

Already in place: the notification is only sent under Wayland (`ui/notification.py`, `is_wanted`); under X11 it is not sent, since it would repeat the question. In the VMs it appears on Debian 13 GNOME, Ubuntu 24.04 GNOME and Debian 13 KDE (Wayland sessions), and not on the three Mint VMs or LMDE (X11 sessions).

Left to check: the defect itself has not been observed yet. In the scenario, no other window is open when the DVD is inserted, and the question always appears in front.

- Check in the Wayland VMs, with another application in front at the insertion, whether the question opens behind it.
- If it does, keep the notification under Wayland. If it does not, consider removing it.

## Choice offered by the system on insertion

On some desktops, the file manager opens its own window when a DVD is inserted, to ask the user what to do: Nemo on Mint Cinnamon and LMDE, Caja on Mint MATE, both with "Eject", "Cancel" and "OK" buttons. Not seen on GNOME, KDE or Xfce. Today the grinrip question opens above that window.

In that case, grinrip should send neither a notification nor an immediate question, and fit into the existing mechanism instead: "Rip with grinrip" offered in the list of actions of that window.

- Grinrip declares itself as an application for video DVDs (`x-content/video-dvd`) to appear in that list. An application cannot choose its place in the list: being first is not guaranteed, but the user can make it the default action.
- The user service must know whether the desktop shows that window, to hold back its own question: a setting of the desktop ("ask what to do"), read differently for Cinnamon and MATE.
- "Rip with grinrip" runs grinrip in full. If the check finds no video DVD to rip, show a message before quitting. That message does not exist yet: today grinrip stops silently, with a line in its log. It is only needed when the user starts grinrip: the service only starts it for a video DVD.

## Configuration

The configuration editor must be in the menu, under Multimedia. Today its entry, "Grinrip – Configuration", is under Settings (`Categories=Settings` in `system/desktop.py`): the category becomes `AudioVideo`, which the menus show as Multimedia.

Adapt the editor if needed: a setting that only makes sense with some desktops is disabled (greyed out) when it does not apply to the system. None of the current settings depends on the desktop; this applies to new ones. For example, the question delay (`dialog_timeout`) would no longer apply where the system window replaces the question.
