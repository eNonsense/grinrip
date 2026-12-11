# Grinrip

Automatic DVD ripping on Linux. Version 0 (proof of concept) runs on Linux Mint Xfce; version 1, in progress, turns it into a Debian package for several distributions and desktops.

- Functional brief: [docs/poc-design.md](docs/poc-design.md), in French. It is the reference; update it when a decision changes it.
- Version 1 brief (Debian package, compatibility, translation): [docs/package.md](docs/package.md). Same rule: update it when a decision changes it.
- Behaviour when a DVD is detected, by desktop (notification under Wayland, the file manager's own window on insertion, menu entry of the editor): [docs/detection-behaviour.md](docs/detection-behaviour.md). Same rule.
- Step-by-step development plan: [PLAN.md](PLAN.md). Follow the steps in order; a step is finished only when its tests pass. When a step is done, append ` ✅ 🕐 YYYY-MM-DD HH:MM` (local time it was finished) to its heading in PLAN.md.

## Conventions

- All source code is in `src/`: entry point `src/grinrip.py`, modules in the `src/grinrip/` package, grouped into subpackages by domain: `config`, `disc`, `tracks`, `encoding`, `delivery`, `system`, `ui` (see step 20 of PLAN.md). `rip.py` (the scenario) and `cli.py` stay at the root of the package.
- Short files: one module per responsibility, about 150 lines at most. Beyond that, split.
- Python 3.12, standard library only (no pip dependency). External tools (HandBrakeCLI, xfconf-query, eject, rsync, scp) are called with `subprocess`.
- Only exception: the whole graphical interface is in GTK 3 through PyGObject (apt packages `python3-gi` and `gir1.2-gtk-3.0`, installed by default on Linux Mint, package dependencies elsewhere). GTK 3 only: neither GTK 4 nor Qt (see package.md). No zenity. The whole interface is in the `ui` subpackage: the windows grinrip shows itself are in `ui/dialogs.py`, except the rip question, in `ui/question.py`; the progress window runs in a separate process (`ui/progress_window.py`) to stay responsive during encoding.
- Code readable by a human above all: explicit names, type annotations, short functions.
- Languages of the code:
  - identifiers in English;
  - comments, docstrings and log messages: in English (since step 22);
  - application messages (windows, errors, command output, help, track names, configuration file comments): written in English in the code, wrapped in `_()` (`ngettext()` for plurals, `N_()` for constants evaluated at import, translated with `_()` where shown), with named placeholders filled after translation (`_("Copy to {host} failed").format(host=…)`), never built from fragments. Translated into French in `po/fr.po` (since step 23; `src/grinrip/i18n.py`). After adding or changing a message, run `tools/update-po.sh` (needs the gettext tools), translate the new entries in `po/fr.po`, and run the tests: `tests/test_i18n.py` checks that every message is translated and that no French string is left in the code.
  - The shell scripts of the package (`data/*.sh`) translate theirs with `eval_gettext` (gettext.sh, domain `grinrip`), with `$name` placeholders; `tools/update-po.sh` extracts them too.
  - The tests run in English (`tests/__init__.py`), whatever the system language.
- Languages of the documents: everything is in English (README, PLAN.md, CLAUDE.md, package.md, manuals), except docs/poc-design.md, which stays in French. Commit messages in English.
- Tests with `unittest` in `tests/`, laid out like the sources (`tests/<subpackage>/test_<module>.py`, one file per module); sample data in `tests/fixtures/` (path: `from tests import FIXTURES`). Run: `python3 -m unittest discover -s tests -t .`
- Tests on the other distributions: containers on a remote test host, reached only through the SSH alias `grinrip-test`; setup and rules in [docs/testing.md](docs/testing.md). Never write the host's name, address or account in the repository.
- External tools of the rip (windows, drive, HandBrakeCLI, network copy, file manager, TMDb, clock): the scenario calls them only through the interfaces in `services.py`; `cli.py` assembles the real implementations, the tests use those in `tests/fakes.py`. A new external tool follows the same path.
- Logic modules (`config/settings.py`, `tracks/language.py`, `tracks/selection.py`, `encoding/naming.py`…) make no external call, so that they can be tested without a DVD.
- Never overwrite an existing `~/.grinrip_config`: only the configuration editor changes it, on "Save", in place (`config/writer.py`, after a backup). Never run `sudo` without the user's confirmation.
- Installation: the Debian package (`debian/`, built with `dpkg-buildpackage`), which replaced the `setup` command at step 28. A dependency added to `system/deps.py` is also added to `debian/control` (`tests/test_package.py` checks it). From the sources, without the package: `tools/install-user-service.sh`.

## Branches and versions

- `develop`: working branch, where all new development happens.
- `main`: released versions only; `develop` is merged into it at each release, with a `vX.Y.Z` tag (semantic versioning, identical to `__version__` in `src/grinrip/__init__.py`).
- `v0`: frozen proof of concept (tag `v0.9.0`), not to be changed any more except for an essential fix.
