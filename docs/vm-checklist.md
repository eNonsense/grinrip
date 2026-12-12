# Desktop VM checklist (steps 31 and 32)

One column per VM of `tests/vms/machines` (and LMDE, installed by hand). Each VM starts from its snapshot `desktop` (the system as installed, the desktop opened, the dependencies of grinrip installed), or from `clean` with `GRINRIP_VM_FROM=clean`, which checks the dependencies from the mirrors (item 1); the package is the one to release. See [testing.md](testing.md), "Running the desktop VM tests", for the commands.

**How:** *auto*: checked by `tests/vms/run.sh test <VM>` (output, grinrip log, screenshots in `~/grinrip-vms/shots/<VM>/` on the test host); *VNC*: looking at the VM, by hand (`ssh -L 5900:127.0.0.1:5900 grinrip-test`, then `vncviewer localhost:5900`) or with `tests/vms/run.sh shot|click|key|type <VM>` (docs/testing.md). Between two manual checks that change the system, revert: `virsh snapshot-revert <VM> clean`.

**Marks:** ✅ passes, ❌ fails (with a note below), ➖ does not apply, blank: not checked yet.

## Checks

| # | Check | How | Ubuntu GNOME | Mint Cinnamon | Mint Xfce | Mint MATE | LMDE Cinnamon | Debian GNOME | Debian KDE |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `apt install ./grinrip_*.deb`: dependencies resolved, no error; the user service is enabled and running in the open session, without logging out | auto |  |  |  |  |  |  |  |
| 2 | Test DVD inserted: grinrip starts by itself (the service sees the disc; it mounts it if the desktop does not) | auto | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 3 | Preparation window: turning disc, steps "Lecture du DVD…" then "Recherche du film sur TMDb…", closed before the question | auto | | | | | | | |
| 4 | Rip question in front, with the countdown; with no answer, the rip starts at its end (10 s in the test VMs, 30 s by default) | auto | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 5 | Title bars: drawn by GTK with the Grinrip icon under GNOME, by the desktop elsewhere, with the icon | VNC | | | | | | | |
| 6 | Progress window: steps, bar, time remaining; then the film in `~/Vidéos/grinrip/` (named after the volume, `BIG_BUCK_BUNNY`, without a TMDb key) | auto | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 7 | Film: English audio first (original language), then French; French and English subtitles; track names in French | auto + VLC | | | | | | | |
| 8 | DVD ejected at the end | auto | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 9 | Films folder opened in the desktop's file manager (Nautilus, Nemo, Thunar, Caja, Dolphin) | auto | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 10 | With a TMDb key: "Big Buck Bunny (2008)" proposed, file named so | VNC | | | | | | | |
| 11 | "Ignorer" in the preparation window: grinrip stops, no question, DVD not ejected; inserted again soon after: not asked again | VNC | | | | | | | |
| 12 | "Non" in the question: nothing ripped, DVD not ejected | VNC | | | | | | | |
| 13 | "Annuler" during the encoding, confirmed: encoding stopped, file in progress deleted | VNC | | | | | | | |
| 14 | Question in front of the window in use, with the keyboard focus, no notification (`run.sh front`) | auto | | | | | | ✅ | ✅ |
| 15 | Configuration editor: entry in the applications menu (Multimedia), every tab, "Enregistrer" changes only the edited lines, after a `.bak` copy | VNC | | | | | | | |
| 16 | Network disk chooser and its "Tester" button; "Tester" button of the TMDb key | VNC | | | | | | | |
| 17 | Error with "Modifier la configuration" (copy enabled to an unreachable host): DVD ejected, message, the button opens the editor | VNC | | | | | | | |
| 18 | DVD left in the drive at login (reboot with it): not offered | VNC | | | | | | | |
| 19 | Everything in French; `LANGUAGE=en grinrip config` in English | VNC | | | | | | | |
| 20 | `apt remove grinrip`: service stopped in the open session, menu entry gone; `apt purge` then reinstall: works again | VNC | | | | | | | |
| 21 | Window of the file manager on insertion (Nemo, Caja): shown with the question above it; "Ripper avec grinrip" in its list; without an answer, the rip starts; the window closes at the ejection | auto + VNC | ➖ | | ➖ | | | ➖ | ➖ |
| 22 | "Toujours effectuer cette action" with "Ripper avec grinrip": the desktop starts grinrip, one question with its countdown, one rip (`run.sh always`) | auto | ➖ | ✅ | ➖ | ✅ | ✅ | ➖ | ➖ |
| 23 | "Ripper avec grinrip" chosen while grinrip prepares the DVD: nothing more starts | VNC | ➖ | | ➖ | | | ➖ | ➖ |

## Notes

2026-12-12 (step 32): the auto checks 2, 4, 6, 8 and 9 passed on the seven VMs (`run.sh test`, from the snapshot `desktop`; check 1 needs `GRINRIP_VM_FROM=clean`, the dependencies being in that snapshot), 14 on Debian 13 GNOME and KDE (`run.sh front`), 22 on Mint Cinnamon, Mint MATE and LMDE (`run.sh always`); the VNC checks are still to do before the release.

Defects found are fixed on `develop`, then checked again on the development PC (step 30) and in the VM concerned (PLAN.md, steps 31 and 32).
