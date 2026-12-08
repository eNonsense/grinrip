# Packaging project

This brief adds new goals to the original project (see [grinrip.md](grinrip.md)): grinrip should become a package that can be installed on Debian-based distributions.

## Overview

The work has three parts:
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
- libdvdcss, needed to read protected DVDs, cannot be a hard dependency: it comes through `libdvd-pkg` (Debian contrib), which is a recommended dependency. `grinrip check` explains how to enable it.

## 3. Broader compatibility

### Distributions

Debian-based distributions:
- Linux Mint
- Ubuntu
- Debian
- other Debian-based distributions

### Desktop environments and window managers

- Xfce
- GNOME
- others

### Automatic launch

Today, grinrip is started by thunar-volman, which only exists under Xfce. It will instead be started by a small systemd user service that watches DVD insertions through udisks (D-Bus) and launches grinrip in the user's session. The same mechanism works on every desktop, Xfce included, so thunar-volman is no longer needed.

The package enables this service for every user (`systemctl --global enable`): grinrip works from the next login, with no setup. Each user can disable it.

### Graphical toolkits

GTK is not available or not the norm on every desktop. Survey the popular alternatives and decide which ones to support.

Decision: survey first. For each target distribution and desktop, list the graphical libraries installed by default, then choose between GTK 3 alone, GTK 3 plus another toolkit (Qt, for example), or GTK 4. The windows stay in GTK 3 until then.
