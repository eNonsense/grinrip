#!/bin/bash
# Runs in a Debian container (host.sh dvd): builds the test DVD of the VMs,
# /out/test-dvd.iso, without any copyrighted content: a 2-minute test pattern,
# PAL 16:9, with what grinrip must handle:
#   - two audio tracks, English (the original language) then French;
#   - two subtitle tracks, French then English, drawn from text by spumux.
# Volume name BIG_BUCK_BUNNY: TMDb finds "Big Buck Bunny" (2008, original
# language English), the open film of the Blender Foundation; the picture is
# only a test pattern, but the name, year and language are real.
set -eu
DURATION=120
work=/tmp/dvd
mkdir -p "$work" /out
cd "$work"

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ffmpeg dvdauthor genisoimage fonts-dejavu-core >/dev/null

echo "--- video and audio"
ffmpeg -loglevel error -y \
    -f lavfi -i "testsrc2=size=720x576:rate=25:duration=$DURATION" \
    -f lavfi -i "sine=frequency=440:duration=$DURATION" \
    -f lavfi -i "sine=frequency=660:duration=$DURATION" \
    -map 0:v -map 1:a -map 2:a -target pal-dvd -aspect 16:9 -ac 2 film.mpg

echo "--- subtitles"
mkdir -p ~/.spumux
ln -sf /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf ~/.spumux/DejaVuSans.ttf
subtitles() {  # $1: file, $2: text; one line every 10 seconds
    local i start end
    : > "$1"
    for i in $(seq 1 $(( DURATION / 10 ))); do
        start=$(( (i - 1) * 10 + 1 ))
        end=$(( start + 5 ))
        printf '%d\n00:%02d:%02d,000 --> 00:%02d:%02d,000\n%s %d\n\n' \
            "$i" $(( start / 60 )) $(( start % 60 )) $(( end / 60 )) $(( end % 60 )) "$2" "$i" >> "$1"
    done
}
subtitles fr.srt "Sous-titre français"
subtitles en.srt "English subtitle"
for language in fr en; do
    cat > "$language.xml" <<EOF
<subpictures format="PAL"><stream>
<textsub filename="$language.srt" characterset="UTF-8" fontsize="28.0" font="DejaVuSans.ttf"
 horizontal-alignment="center" vertical-alignment="bottom" left-margin="60" right-margin="60"
 bottom-margin="40" subtitle-fps="25" movie-fps="25" movie-width="720" movie-height="576"/>
</stream></subpictures>
EOF
done
spumux -s 0 fr.xml < film.mpg > film-fr.mpg 2>/dev/null
spumux -s 1 en.xml < film-fr.mpg > film-subtitled.mpg 2>/dev/null

echo "--- DVD structure and image"
cat > dvd.xml <<'EOF'
<dvdauthor dest="dvd">
  <vmgm/>
  <titleset>
    <titles>
      <video format="pal" aspect="16:9"/>
      <audio lang="en"/>
      <audio lang="fr"/>
      <subpicture lang="fr"/>
      <subpicture lang="en"/>
      <pgc><vob file="film-subtitled.mpg"/></pgc>
    </titles>
  </titleset>
</dvdauthor>
EOF
VIDEO_FORMAT=PAL dvdauthor -x dvd.xml 2>/dev/null
genisoimage -quiet -dvd-video -V BIG_BUCK_BUNNY -o /out/test-dvd.iso dvd
ls -l /out/test-dvd.iso
