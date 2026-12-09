# Sourced by host.sh: the installer images, downloaded once into $vms/isos and checked.

# Fields of the line of `machines` for the VM $1, in the variables family,
# iso_folder, checksums, iso_pattern and desktop; fails if the VM is unknown.
read_machine() {
    local name
    while read -r name family iso_folder checksums iso_pattern desktop; do
        [ "$name" = "$1" ] && return 0
    done < <(grep -v -E '^\s*(#|$)' "$here/machines")
    echo "unknown VM: $1 (see tests/vms/machines)" >&2
    return 1
}

# Downloads the installer image of the current VM if needed, checks its SHA-256,
# and prints its path.
fetch_iso() {
    local sums line sum file path
    mkdir -p "$vms/isos"
    sums="$(curl -fsSL "$iso_folder/$checksums")" || { echo "cannot read $iso_folder/$checksums" >&2; return 1; }
    line="$(printf '%s\n' "$sums" | grep -E " \*?$iso_pattern\$" | tail -n 1)"
    [ -n "$line" ] || { echo "no image matching $iso_pattern in $checksums" >&2; return 1; }
    sum="${line%% *}"
    file="${line##* }"
    file="${file#\*}"
    path="$vms/isos/$file"
    if ! echo "$sum  $path" | sha256sum --check --status 2>/dev/null; then
        echo "--- download of $file" >&2
        curl -fL --retry 3 -C - -o "$path" "$iso_folder/$file" >&2 || return 1
        echo "$sum  $path" | sha256sum --check --status \
            || { echo "wrong SHA-256 for $file: removed" >&2; rm -f "$path"; return 1; }
    fi
    echo "$path"
}
