#!/bin/sh
# Runs as root in the "build" image: builds the Debian package from a copy of
# /src (read-only), as the tester user, puts it in /out, then checks it with
# lintian. Exit code 0 when the build succeeds and lintian finds no error.
set -u
build=/home/tester/build
mkdir -p "$build" && cp -a /src "$build/grinrip" && chown -R tester "$build" || exit 2

echo "--- dpkg-buildpackage"
if ! su tester -c "cd $build/grinrip && dpkg-buildpackage -us -uc -b" >"$build/build.log" 2>&1; then
    tail -n 30 "$build/build.log"
    exit 1
fi
cp "$build"/grinrip_*_all.deb /out/

echo "--- lintian"
su tester -c "lintian --fail-on error $build/grinrip_*_all.deb"
