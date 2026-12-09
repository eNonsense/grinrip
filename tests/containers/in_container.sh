#!/bin/sh
# Runs in a test container, from the sources mounted read-only on /src:
# the unit tests (GTK ones on a virtual display), then "grinrip.py check".
# Exit code 0 when both pass; "check" may only miss libdvdcss (libdvd-pkg is
# not installed in the images).
cd /src || exit 2
status=0

echo "--- unit tests"
xvfb-run -a python3 -m unittest discover -s tests -t . || status=1

echo "--- grinrip check"
report="$(python3 src/grinrip.py check)"
check_status=$?
echo "$report"
if [ "$check_status" -ne 0 ]; then
    unexpected="$(echo "$report" | grep '✘' | grep -v 'libdvdcss')"
    if [ -n "$unexpected" ] || ! echo "$report" | grep -q '✘'; then
        status=1
    fi
fi
exit "$status"
