#!/bin/bash
# Runs on the test host (docs/testing.md): builds the image of each distribution
# (two builds at a time, cached by Docker), then runs in_container.sh in each
# image, one after the other, and prints a summary.
# Uses the rootless Docker of the test account when it has one: the images then
# live in its home folder, apart from the host's own Docker and services.
#
# Usage: host.sh SOURCES [DISTRIBUTION...]   (all distributions without argument)
# GRINRIP_TEST_BUILDS: number of image builds at a time (default 2).
set -u
sources="$(cd "$1" && pwd)" || exit 2
shift
here="$sources/tests/containers"
max_builds="${GRINRIP_TEST_BUILDS:-2}"

rootless_socket="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
if [ -z "${DOCKER_HOST:-}" ] && [ -S "$rootless_socket" ]; then
    export DOCKER_HOST="unix://$rootless_socket"
fi

if [ $# -gt 0 ]; then
    selected=("$@")
else
    mapfile -t selected < <(grep -v '^#' "$here/distributions" | awk 'NF {print $1}')
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir "$work/context"
cp "$sources/src/grinrip/system/deps.py" "$here/apt_packages.py" "$work/context/"

base_image() {
    awk -v name="$1" '$1 == name {print $2}' "$here/distributions"
}

# Builds the image of one distribution; its log and exit code go to $work.
build() {
    local name="$1"
    docker build --pull --progress=plain --build-arg BASE="$(base_image "$name")" \
        -t "grinrip-test/$name" -f "$here/Containerfile" "$work/context" >"$work/$name.log" 2>&1
    echo $? >"$work/$name.built"
}

show_build_error() {
    local log="$work/$1.log"
    # The lines that say which package is missing or failed, then the end of the log
    grep -E '^(#[0-9]+ [0-9.]+ )?(E:|ERROR)' "$log" | sort -u | tail -n 20
    echo "(build log: last 15 lines)"
    tail -n 15 "$log"
}

declare -A result
for name in "${selected[@]}"; do
    if [ -z "$(base_image "$name")" ]; then
        echo "Unknown distribution: $name" >&2
        result[$name]="unknown"
        continue
    fi
    while [ "$(jobs -rp | wc -l)" -ge "$max_builds" ]; do
        wait -n
    done
    echo "=== build $name ($(base_image "$name"))"
    build "$name" &
done
wait

failed=0
for name in "${selected[@]}"; do
    [ -z "${result[$name]:-}" ] || { failed=1; continue; }
    echo "=== $name"
    if [ "$(cat "$work/$name.built")" != 0 ]; then
        show_build_error "$name"
        result[$name]="image build failed"; failed=1
    elif docker run --rm --label grinrip=test -v "$sources:/src:ro" "grinrip-test/$name" \
            sh /src/tests/containers/in_container.sh; then
        result[$name]="ok"
    else
        result[$name]="FAILED"; failed=1
    fi
done

# Former versions of the images, now untagged, and build cache older than a week
docker image prune --force --filter label=grinrip=test >/dev/null
docker builder prune --force --filter until=168h >/dev/null

echo "=== Summary"
for name in "${selected[@]}"; do
    echo "$name: ${result[$name]}"
done
exit "$failed"
