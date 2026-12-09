#!/bin/sh
# Manages the desktop virtual machines of step 31 on the remote test host
# (docs/testing.md). Copies the working tree there, like
# tests/containers/run.sh, then runs host.sh.
#
# Usage: tests/vms/run.sh COMMAND [VM...]   (commands: see host.sh)
# GRINRIP_TEST_HOST: SSH host (default: the grinrip-test alias);
#                    "local" runs host.sh here (on the test host itself).
# GRINRIP_VMS: folder of the VMs on the test host (passed on).
set -eu
root="$(cd "$(dirname "$0")/../.." && pwd)"
host="${GRINRIP_TEST_HOST:-grinrip-test}"

if [ "$host" = "local" ]; then
    exec bash "$root/tests/vms/host.sh" "$root" "$@"
fi

# A folder of its own: a long VM test must not see its sources replaced by a container run.
remote="src/$(hostname)-vms"
if [ "${1:-}" = "status" ]; then  # often repeated (watch): the scripts already copied are enough
    exec ssh -q "$host" "bash '$remote/tests/vms/host.sh' '$remote' status"
fi
ssh "$host" "mkdir -p '$remote'"
rsync -a --delete --exclude=.git --filter=':- .gitignore' "$root/" "$host:$remote/"
exec ssh "$host" "GRINRIP_VMS='${GRINRIP_VMS:-}' bash '$remote/tests/vms/host.sh' '$remote' $*"
