# Images of the test containers, sourced by host.sh (bash): built in the
# background, a few at a time, while the tests of the distributions whose
# images are ready already run.
# Needs: $here (tests/containers), $work (temporary folder holding the build
# context in $work/context), $max_builds.

base_image() {
    awk -v name="$1" '$1 == name {print $2}' "$here/distributions"
}

# Builds one image (distribution, target); its log goes to $work, then its exit
# code, written last: its presence says the build is over.
build_image() {
    local name="$1" target="$2" status
    docker build --pull --progress=plain --build-arg BASE="$(base_image "$name")" --target "$target" \
        -t "grinrip-test/$name-$target" -f "$here/Containerfile" "$work/context" >"$work/$name-$target.log" 2>&1
    status=$?
    echo "$status" >"$work/$name-$target.tmp" && mv "$work/$name-$target.tmp" "$work/$name-$target.built"
}

# Builds the images "distribution target" given, in this order, $max_builds at a
# time. Run in the background.
build_images() {
    local image
    for image in "$@"; do
        while [ "$(jobs -rp | wc -l)" -ge "$max_builds" ]; do
            wait -n
        done
        build_image $image &
    done
    wait
}

# Waits for the build of an image to end; true if it succeeded, otherwise
# shows why it failed.
image_ready() {
    local name="$1" target="$2" log="$work/$1-$2.log"
    if [ ! -e "$work/$name-$target.built" ]; then
        echo "(waiting for the $target image of $name)"
        while [ ! -e "$work/$name-$target.built" ]; do
            sleep 2
        done
    fi
    [ "$(cat "$work/$name-$target.built")" = 0 ] && return 0
    echo "Build of the $target image of $name failed:"
    grep -E '^(#[0-9]+ [0-9.]+ )?(E:|ERROR)' "$log" | sort -u | tail -n 20
    echo "(build log: last 15 lines)"
    tail -n 15 "$log"
    return 1
}
