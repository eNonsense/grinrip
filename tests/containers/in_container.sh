#!/bin/sh
# Runs in a test container, as the tester user, with the sources mounted
# read-only on /src: the unit tests (GTK ones on a virtual display), then
# "grinrip check". Exit code 0 when both pass; "check" may only miss libdvdcss
# (libdvd-pkg does not build it without being asked).
#
# Usage: in_container.sh sources     the code of /src/src (step 27)
#        in_container.sh installed   the code installed by the Debian package (step 29)
cd /src || exit 2
case "${1:-sources}" in
    sources) grinrip="python3 src/grinrip.py" ;;
    installed) grinrip="grinrip"; export GRINRIP_CODE=/usr/share/grinrip ;;
    *) echo "Usage: $0 sources|installed" >&2; exit 2 ;;
esac
status=0

echo "--- unit tests"
python3 -c "import tests, grinrip; print('code tested:', grinrip.__file__)"
xvfb-run -a python3 -m unittest discover -s tests -t . || status=1

echo "--- grinrip check"
report="$($grinrip check)"
check_status=$?
echo "$report"
if [ "$check_status" -ne 0 ]; then
    unexpected="$(echo "$report" | grep '✘' | grep -v 'libdvdcss')"
    if [ -n "$unexpected" ] || ! echo "$report" | grep -q '✘'; then
        status=1
    fi
fi
exit "$status"
