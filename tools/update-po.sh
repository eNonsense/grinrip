#!/bin/sh
# Extracts the messages of the sources (Python, and the shell scripts of data/)
# into po/grinrip.pot, then merges it into
# every po/*.po: new messages are added untranslated, removed ones are dropped.
# Needs the gettext tools (apt package gettext). Translate the new entries, then
# run the tests: tests/test_i18n.py checks that every message is translated.
set -e
cd "$(dirname "$0")/.."
find src -name '*.py' | sort | xgettext --language=Python --from-code=UTF-8 \
    --keyword=N_ --keyword=ngettext:1,2 --package-name=grinrip \
    --add-comments=Translators: --sort-by-file --files-from=- --output=po/grinrip.pot
# Shell scripts of the package (eval_gettext of gettext.sh)
xgettext --language=Shell --from-code=UTF-8 --keyword=eval_gettext --package-name=grinrip \
    --add-comments=Translators: --sort-by-file --join-existing --output=po/grinrip.pot data/*.sh
for po in po/*.po; do
    msgmerge --quiet --update --no-fuzzy-matching --backup=none --sort-by-file "$po" po/grinrip.pot
    msgattrib --no-obsolete --output-file="$po" "$po"
done
