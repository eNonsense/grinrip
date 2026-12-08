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
- Translate the messages shown by the application (i18n).

## 2. Debian packaging

Build a `.deb` package that installs grinrip and its dependencies.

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

### Graphical toolkits

GTK is not available or not the norm on every desktop. Survey the popular alternatives and decide which ones to support.
