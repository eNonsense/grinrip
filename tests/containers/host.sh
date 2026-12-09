#!/bin/bash
# Runs on the test host (docs/testing.md): builds the images of each
# distribution in the background (two builds at a time, cached by Docker, see
# images.sh) and, for each distribution, as soon as its images are ready:
#   sources  the tests and "grinrip check" from the sources (in_container.sh);
#   package  the Debian package, built once on $PACKAGE_DISTRIBUTION and checked
#            by lintian (package_build.sh), installed by apt in the bare
#            distribution, then the tests and "grinrip check" on the installed
#            code (package_install.sh).
# One package for all, as published: built on Debian, it is compressed with xz,
# which every dpkg reads (Ubuntu's dpkg-deb uses zstd). Debian's lintian is also
# the strictest (Ubuntu's rejects the "unstable" distribution of the changelog).
# Uses the rootless Docker of the test account when it has one: the images then
# live in its home folder, apart from the host's own Docker and services.
#
# Usage: host.sh SOURCES [--sources|--package] [DISTRIBUTION...]
#        (both phases and all distributions by default)
# GRINRIP_TEST_BUILDS: number of image builds at a time (default 2).
# GRINRIP_PACKAGE_OUT: folder where to keep a copy of the package built.
set -u
sources="$(cd "$1" && pwd)" || exit 2
shift
here="$sources/tests/containers"
max_builds="${GRINRIP_TEST_BUILDS:-2}"
PACKAGE_DISTRIBUTION=debian-13

phases=(sources package)
case "${1:-}" in
    --sources) phases=(sources); shift ;;
    --package) phases=(package); shift ;;
esac
targets=()
for phase in "${phases[@]}"; do
    case "$phase" in
        sources) targets+=(sources) ;;
        package) targets+=(clean) ;;
    esac
done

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
source "$here/images.sh"

run_container() {
    docker run --rm --label grinrip=test -v "$sources:/src:ro" "$@"
}

sources_phase() {
    local name="$1"
    image_ready "$name" sources || return 1
    run_container "grinrip-test/$name-sources" sh /src/tests/containers/in_container.sh sources
}

# Builds the package once, into $work/out; true if it is there.
build_package() {
    [ -e "$work/out/built" ] && return 0
    [ -e "$work/out" ] && return 1  # already tried, failed
    mkdir "$work/out"
    echo "--- package built on $PACKAGE_DISTRIBUTION"
    image_ready "$PACKAGE_DISTRIBUTION" build || return 1
    run_container --user root -v "$work/out:/out" "grinrip-test/$PACKAGE_DISTRIBUTION-build" \
        sh /src/tests/containers/package_build.sh || return 1
    touch "$work/out/built"
    if [ -n "${GRINRIP_PACKAGE_OUT:-}" ]; then  # kept for the VMs (tests/vms/host.sh package)
        cp "$work/out"/grinrip_*_all.deb "$GRINRIP_PACKAGE_OUT/"
    fi
}

package_phase() {
    local name="$1"
    build_package || return 1
    image_ready "$name" clean || return 1
    docker volume create --label grinrip=test "grinrip-apt-$name" >/dev/null
    run_container --user root -v "$work/out:/out:ro" -v "grinrip-apt-$name:/var/cache/apt/archives" \
        "grinrip-test/$name-clean" sh /src/tests/containers/package_install.sh
}

# Images to build: the targets of each distribution, and the build image.
declare -A result
images=()
case " ${phases[*]} " in *" package "*) images+=("$PACKAGE_DISTRIBUTION build") ;; esac
for name in "${selected[@]}"; do
    if [ -z "$(base_image "$name")" ]; then
        echo "Unknown distribution: $name" >&2
        result[$name]="unknown distribution"
        continue
    fi
    for target in "${targets[@]}"; do
        images+=("$name $target")
    done
done
echo "=== ${#images[@]} images to build or update, $max_builds at a time, in the background"
build_images "${images[@]}" &
builder=$!

failed=0
for name in "${selected[@]}"; do
    [ -z "${result[$name]:-}" ] || { failed=1; continue; }
    for phase in "${phases[@]}"; do
        echo "=== $name: $phase"
        if "${phase}_phase" "$name"; then
            result[$name]+="$phase ok  "
        else
            result[$name]+="$phase FAILED  "; failed=1
        fi
    done
done

wait "$builder"
# Former versions of the images, now untagged, and build cache older than a week
docker image prune --force --filter label=grinrip=test >/dev/null
docker builder prune --force --filter until=168h >/dev/null

echo "=== Summary"
for name in "${selected[@]}"; do
    echo "$name: ${result[$name]}"
done
exit "$failed"
