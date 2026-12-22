# Choice of the audio and subtitle tracks

Algorithms that choose the tracks of the film, drawn as flowcharts. The rules themselves are in [poc-design.md](poc-design.md) (sections « Pistes audio » and « Sous-titres »), the reference; this page follows the code and must be updated with it.

Settings used (`~/.grinrip_config`), with their default values:

| Setting | Default | Role |
|---|---|---|
| `[audio] dub_language` | `fr` | dubbing language, kept second |
| `[audio] fallback_language` | `en` | kept second when the disc has no dubbing track |
| `[subtitles] languages` | `fr, en` | subtitle languages, in order |
| `[subtitles] hearing_impaired` | `yes` | also keep the subtitles for the deaf and hard of hearing (SDH) |
| `[subtitles] forced` | `yes` | add a « (forced) » track per audio language kept |

Languages are compared as two-letter codes (`fra`, `fre` → `fr`, `tracks/langcodes.py`); `und` is a track whose language the DVD does not give.

## Overview

```mermaid
flowchart TD
    scan["Scan of the DVD<br/>(audio and subtitle tracks of each title)"]
    vo["1. Original language<br/>tracks/tmdb.py (before the question), tracks/language.py"]
    audio["2. Audio tracks kept<br/>tracks/selection.py"]
    subs["3. Subtitle tracks kept<br/>tracks/subtitles.py: select_subtitles"]
    search["4. HandBrake's forced subtitle search<br/>encoding/forced_step.py, before the encoding"]
    encode["Encoding of video and audio (HandBrake)"]
    read["Subtitles read on the DVD, added by mkvmerge"]
    scan --> vo --> audio --> subs --> search --> encode --> read
```

The TMDb search of step 1 is done in the preparation window, right after the scan of the main title and before the rip question: it also gives the file name and tells a film from a series (a film found on TMDb rips the main title alone). The rest of steps 1 to 3 is pure logic, done for each title once the user has answered; step 4 reads the disc (one HandBrake search per language).

## 1. Original language

```mermaid
flowchart TD
    start(["Audio tracks of the disc"]) --> cand["Candidate languages: those of the tracks<br/>that are neither commentary nor audio description,<br/>in the order of the disc, without duplicates"]
    cand --> key{"A TMDb key?<br/>(the personal key of the configuration,<br/>otherwise grinrip's own key)"}
    key -- no --> deduce
    key -- yes --> query["Search TMDb with the volume name, cleaned<br/>(STAR_WARS_EP4_PAL → star wars ep4)"]
    query --> results{"Results?"}
    results -- "network error, key refused" --> deduce
    results -- "none" --> shorten{"More than 2 words?"}
    shorten -- yes --> pop["Remove the last word"] --> query
    shorten -- no --> deduce
    results -- yes --> best["Keep, among the first 10 results (films and series):<br/>1. the first whose original language is on the disc<br/>and is not the dubbing language;<br/>2. otherwise the first whose original language is on the disc;<br/>3. otherwise the first result"]
    best --> ondisc{"Its original language is<br/>among the candidates?"}
    ondisc -- yes --> vo(["Original language = TMDb's"])
    ondisc -- no --> deduce

    subgraph deduce ["Deduction from the tracks (language.py)"]
        d1{"A known language other than<br/>dubbing (fr) and fallback (en)?"}
        d1 -- yes --> r1(["The first one, in the order of the disc"])
        d1 -- no --> d2{"Fallback language (en) present?"}
        d2 -- yes --> r2(["en"])
        d2 -- no --> d3{"Dubbing language (fr) present?"}
        d3 -- yes --> r3(["fr"])
        d3 -- no --> d4{"Any candidate?"}
        d4 -- yes --> r4(["First candidate (may be und)"])
        d4 -- no --> r5(["Language of the first track of the disc, or und"])
    end
```

Why the dubbing language counts last in TMDb's results: nearly every DVD sold in France has a French track, which says nothing of the film. For the volume « Affreux_DVD », « Les Affreux » (French) came before « Affreux, sales et méchants » (Italian); the Italian film wins because Italian is on the disc.

## 2. Audio tracks kept

### Languages kept

```mermaid
flowchart TD
    start(["Original language (VO)"]) --> usable["Usable tracks: neither commentary<br/>nor audio description"]
    usable --> first["Keep the VO, first"]
    first --> isdub{"VO = dubbing language (fr)?"}
    isdub -- yes --> only(["Only fr"])
    isdub -- no --> hasdub{"A usable fr track?"}
    hasdub -- yes --> second["Second language: fr"]
    hasdub -- no --> fallback["Second language: en (fallback)"]
    second --> check{"Second language on the disc<br/>and different from the VO?"}
    fallback --> check
    check -- yes --> two(["VO, then the second language"])
    check -- no --> one(["VO only"])
```

Examples (dubbing `fr`, fallback `en`):

| Tracks of the disc | VO | Languages kept |
|---|---|---|
| ko, fr, en | ko | ko, fr |
| en, fr | en | en, fr |
| fr, en | fr | fr |
| ko, en | ko | ko, en |
| en, de | en | en |

### Track kept for each language

```mermaid
flowchart TD
    start(["For each language kept, in order"]) --> cands["Usable tracks of this language"]
    cands --> any{"A track of this language?"}
    any -- yes --> m(["The first one, in the order of the disc<br/>(a 5.1 track is converted to stereo by the encoding)"])
    any -- no --> none(["No track for this language"])
    m & none --> done{"No track kept at all?"}
    done -- yes --> silent(["Never a silent film: keep the first usable track,<br/>or else the first track of the disc"])
    done -- no --> result(["The first track kept is the default track (VO)"])
```

Why the first track and not a stereo one: the main soundtrack comes first on the disc, and a later track of the same language is often a commentary that nothing marks. On Easy Rider, the English 5.1 track is followed by an English stereo track that is a commentary, flagged neither in its name nor in its attributes; the former rule, stereo preferred over 5.1, kept that commentary (step 26 septies bis).

## 3. Subtitle tracks kept

The subtitles are kept as images (VobSub), in separate tracks. Commentary tracks are set aside first.

```mermaid
flowchart TD
    start(["Subtitle tracks of the title"]) --> usable["Usable tracks: not commentary"]
    usable --> normal["Normal tracks: for each language of [subtitles] languages,<br/>in that order, the first track that is neither SDH nor forced"]
    normal --> sdh{"hearing_impaired = yes?"}
    sdh -- yes --> addsdh["SDH tracks: for each language, in order,<br/>the first SDH track"]
    sdh -- no --> undkind
    addsdh --> undkind
    undkind{"No usable track in any language<br/>of [subtitles] languages?"}
    undkind -- yes --> und["Last resort: the first track of undetermined<br/>language (und), named « Unknown language »"]
    undkind -- no --> forced
    und --> forced
    forced{"forced = yes?"}
    forced -- no --> out
    forced -- yes --> loop["For each audio language kept, in order:<br/>find the source of its forced subtitles (below)"]
    loop --> out(["Output order: normal, SDH, undetermined, forced.<br/>Only the forced track of the VO is enabled by default"])
```

« The first track » settles the DVDs that offer several tracks of the same kind for one language (« Wide Screen » and « Letterbox »). The undetermined track covers the DVDs that declare no language: Mean Streets has a single subtitle track, French in fact, with no language on the disc.

### Source of the forced subtitles of a language

```mermaid
flowchart TD
    start(["Audio language kept"]) --> flagged{"A track of this language<br/>flagged as forced on the DVD?"}
    flagged -- yes --> whole(["Source: that track, kept whole<br/>no search for this language"])
    flagged -- no --> normal{"A normal track of this language?"}
    normal -- yes --> assumed["Assumed source: the normal track,<br/>forced-flagged images only"]
    normal -- no --> sdh{"An SDH track of this language?"}
    sdh -- yes --> assumed2["Assumed source: the SDH track,<br/>forced-flagged images only"]
    sdh -- no --> none(["No forced track for this language"])
    assumed --> search(["To be searched by HandBrake (step 4)"])
    assumed2 --> search
```

A track flagged as forced as a whole has no image flagged one by one: keeping only its flagged images would empty it, so it is kept whole. On Star Wars VI, HandBrake's search chose in French the full track, for a single flagged image, instead of the dedicated track (27 images): a flagged track is therefore never searched.

## 4. HandBrake's forced subtitle search

Done before the encoding of each title, for the forced tracks whose source is only assumed. HandBrake searches only in the language of the first audio track: grinrip runs one search per language, each time with that language's audio track first.

```mermaid
flowchart TD
    start(["Forced track with an assumed source"]) --> run["HandBrakeCLI --subtitle scan<br/>audio track of the language placed first<br/>(reads the whole film, about 12 minutes)"]
    run --> found{"HandBrake found a track?<br/>(forced-flagged images, or a track<br/>used 10 % of the time or less)"}
    found -- "no" --> drop(["Forced track removed: it would be empty"])
    found -- "flagged images in a full track" --> img(["Source: that track,<br/>forced-flagged images only"])
    found -- "track used 10 % of the time or less" --> ded(["Source: that dedicated track, kept whole<br/>(Deadpool: unflagged forced tracks)"])
    img & ded --> log["Track chosen written in grinrip's log"]
    ded --> twice{"Is that dedicated track also kept<br/>as the normal track of its language?"}
    twice -- yes --> other{"Another normal track of the language,<br/>in the same format (« Wide Screen »…)?"}
    other -- yes --> swap(["It becomes the normal track"])
    other -- no --> dropn(["The normal track is dropped:<br/>only the forced track is kept"])
```

The normal track of a language is its first track, which may be the dedicated forced track itself: on Le Sel de la Terre, the search found track 1, the first French track, which only holds the translation of the passages in Portuguese; the full French track is track 2. Without the last check, the film had track 1 twice and not track 2.

Known limit: a sparse track that is not a forced track (mislabelled bonus subtitles) can be chosen by HandBrake; it would then show during the film.

## Result in the file

| Track | Order | Default |
|---|---|---|
| Audio, VO | 1 | yes |
| Audio, second language | 2 | no |
| Subtitles, normal, per language | after | no |
| Subtitles, SDH, per language | after | no |
| Subtitles « Unknown language » (only without any track in the wanted languages) | after | no |
| Subtitles « VO (forced) » | after | **yes**: shows by itself with the default audio, only during the passages concerned |
| Subtitles « second language (forced) » | last | no: to choose in the player when listening in the second language |
