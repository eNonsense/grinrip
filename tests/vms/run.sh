#!/bin/sh
# Manages the desktop virtual machines of step 31 on the remote test host
# (docs/testing.md). Copies the working tree there, like
# tests/containers/run.sh, then runs host.sh.
#
# Usage: tests/vms/run.sh COMMAND [VM...]   (commands: see host.sh)
#   shot VM: the screenshot is also copied here, to $GRINRIP_VM_SHOTS
#            (default ~/.cache/grinrip-vms), and its local path printed.
# GRINRIP_TEST_HOST: SSH host (default: the grinrip-test alias);
#                    "local" runs host.sh here (on the test host itself).
# GRINRIP_VMS: folder of the VMs on the test host (passed on).
# GRINRIP_VM_WRITE_MB_S: limit of the VM disk writes, MB/s (passed on; see install.sh).
# GRINRIP_VM_PARALLEL: VMs tested at a time by "test" (passed on; default: what the host can run).
# GRINRIP_VM_FROM: "clean" to test from the system as installed, not the snapshot "desktop" (passed on).
set -eu
root="$(cd "$(dirname "$0")/../.." && pwd)"
host="${GRINRIP_TEST_HOST:-grinrip-test}"

if [ "$host" = "local" ]; then
    exec bash "$root/tests/vms/host.sh" "$root" "$@"
fi

# A folder of its own: a long VM test must not see its sources replaced by a container run.
remote="src/$(hostname)-vms"
# Each argument quoted for the remote shell (a text to type may hold spaces and quotes).
quote_all() {
    for argument in "$@"; do
        printf "'%s' " "$(printf '%s' "$argument" | sed "s/'/'\\\\''/g")"
    done
}

# Often repeated (watch, screenshots, clicks): no copy of the working tree, as long as
# the VM scripts copied there are the same as here.
case "${1:-}" in
    status|shot|click|move|scroll|key|type)
        stamp() { LC_ALL=C cat tests/vms/*.sh tests/vms/*.py 2>/dev/null | md5sum | cut -d' ' -f1; }
        here_stamp="$(cd "$root" && stamp)"
        there_stamp="$(ssh -q "$host" "cd '$remote' 2>/dev/null && LC_ALL=C cat tests/vms/*.sh tests/vms/*.py 2>/dev/null | md5sum | cut -d' ' -f1")"
        if [ "$here_stamp" != "$there_stamp" ]; then
            ssh -q "$host" "mkdir -p '$remote'"
            rsync -a --delete --exclude=.git --filter=':- .gitignore' "$root/" "$host:$remote/"
        fi
        if [ "$1" = "shot" ]; then
            [ $# -eq 2 ] || { echo "usage: $0 shot VM" >&2; exit 2; }
            line="$(ssh -q "$host" "bash '$remote/tests/vms/host.sh' '$remote' $(quote_all shot "$2")")" || exit 1
            local_dir="${GRINRIP_VM_SHOTS:-$HOME/.cache/grinrip-vms}"
            mkdir -p "$local_dir"
            local_file="$local_dir/$2-$(date +%H%M%S).png"
            scp -q "$host:${line%% *}" "$local_file" || exit 1
            echo "$local_file ${line##* }"  # local path, then the size of the screen
            exit 0
        fi
        exec ssh -q "$host" "bash '$remote/tests/vms/host.sh' '$remote' $(quote_all "$@")" ;;
esac
ssh "$host" "mkdir -p '$remote'"
rsync -a --delete --exclude=.git --filter=':- .gitignore' "$root/" "$host:$remote/"
exec ssh "$host" "GRINRIP_VMS='${GRINRIP_VMS:-}' GRINRIP_VM_WRITE_MB_S='${GRINRIP_VM_WRITE_MB_S:-}' GRINRIP_VM_PARALLEL='${GRINRIP_VM_PARALLEL:-}' GRINRIP_VM_FROM='${GRINRIP_VM_FROM:-}' bash '$remote/tests/vms/host.sh' '$remote' $(quote_all "$@")"
