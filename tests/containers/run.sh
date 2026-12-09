#!/bin/sh
# Runs grinrip's tests in a container per targeted distribution, on the remote
# test host (docs/testing.md). Copies the working tree there, uncommitted
# changes included, into a folder of its own for this PC, then runs host.sh.
#
# Usage: tests/containers/run.sh [DISTRIBUTION...]   (see tests/containers/distributions)
# GRINRIP_TEST_HOST: SSH host (default: the grinrip-test alias);
#                    "local" runs against the local Docker (on the test host itself).
set -eu
root="$(cd "$(dirname "$0")/../.." && pwd)"
host="${GRINRIP_TEST_HOST:-grinrip-test}"

if [ "$host" = "local" ]; then
    exec bash "$root/tests/containers/host.sh" "$root" "$@"
fi

remote="src/$(hostname)"
ssh "$host" "mkdir -p '$remote'"
rsync -a --delete --exclude=.git --filter=':- .gitignore' "$root/" "$host:$remote/"
exec ssh "$host" bash "$remote/tests/containers/host.sh" "$remote" "$@"
