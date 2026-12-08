"""Sélection des pistes de sous-titres, dont les sous-titres forcés.

Sous-titres forcés : quand un personnage parle une autre langue que celle de la
piste audio, le DVD affiche automatiquement la traduction, même sous-titres
désactivés. Sur le DVD, ce sont soit des images marquées « forcées » dans la piste
de sous-titres de la langue audio, soit une piste dédiée, presque vide et non
marquée. Pour garder ce fonctionnement, on ajoute pour chaque langue audio
conservée une piste « (forcés) » ; celle de la VO est activée par défaut, pour
s'afficher d'elle-même avec la piste audio par défaut. La piste qui les porte est
d'abord supposée (select_subtitles), puis fixée par la recherche de HandBrake
(apply_forced_search ; voir forced_search.py).

Logique pure : aucun appel externe.
"""

from dataclasses import dataclass, replace

from grinrip.disc.scan import SubtitleTrack


@dataclass(frozen=True)
class SubtitleOutput:
    """Une piste de sous-titres du fichier produit."""

    source: SubtitleTrack
    forced: bool = False  # piste des sous-titres forcés d'une langue audio, nommée « (forcés) »
    forced_only: bool = False  # ne garder de la source que les images marquées « forcées »
    default: bool = False  # affichée automatiquement à la lecture


@dataclass(frozen=True)
class ForcedTrack:
    """Piste du DVD qui porte les sous-titres forcés d'une langue, trouvée par HandBrake."""

    number: int  # numéro de piste du DVD (à partir de 1)
    flagged_only: bool  # images marquées « forcées » d'une piste complète ; sinon piste dédiée, gardée entière


def select_subtitles(
    subtitles: tuple[SubtitleTrack, ...],
    languages: tuple[str, ...],
    hearing_impaired: bool,
    forced: bool,
    audio_languages: list[str],
) -> list[SubtitleOutput]:
    """Ordre : normaux par langue, puis pour malentendants, puis forcés par langue audio.

    Seule la piste forcée de la VO (première langue audio) est activée par défaut.
    """
    usable = [t for t in subtitles if not t.commentary]
    outputs = [SubtitleOutput(t) for t in _per_language(usable, languages, _is_normal)]
    if hearing_impaired:
        outputs += [SubtitleOutput(t) for t in _per_language(usable, languages, lambda t: t.hearing_impaired)]
    if forced:
        for position, language in enumerate(audio_languages):
            source = forced_source(usable, language)
            if source:
                outputs.append(SubtitleOutput(source, forced=True, forced_only=True, default=position == 0))
    return outputs


def apply_forced_search(outputs: list[SubtitleOutput], subtitles: tuple[SubtitleTrack, ...],
                        found: dict[str, ForcedTrack | None]) -> list[SubtitleOutput]:
    """Remplace la piste forcée supposée de chaque langue cherchée par celle trouvée par HandBrake.

    Si HandBrake n'a rien trouvé pour une langue, sa piste forcée est retirée : elle
    serait vide. Les langues absentes de `found` (non cherchées) gardent la piste supposée.
    """
    result = []
    for output in outputs:
        language = output.source.language
        if not output.forced or language not in found:
            result.append(output)
            continue
        track = found[language]
        source = next((t for t in subtitles if track and t.number == track.number), None)
        if track and source:
            result.append(replace(output, source=source, forced_only=track.flagged_only))
    return result


def forced_source(subtitles: list[SubtitleTrack], language: str) -> SubtitleTrack | None:
    """Piste d'où extraire les sous-titres forcés d'une langue.

    Une piste entièrement marquée « forcée » si le DVD en a une ; sinon la piste
    normale de cette langue, dont seules les images forcées seront gardées.
    """
    in_language = [t for t in subtitles if t.language == language]
    for is_kind in (lambda t: t.forced, _is_normal, lambda t: t.hearing_impaired):
        match = next((t for t in in_language if is_kind(t)), None)
        if match:
            return match
    return None


def _is_normal(track: SubtitleTrack) -> bool:
    return not track.hearing_impaired and not track.forced


def _per_language(subtitles: list[SubtitleTrack], languages: tuple[str, ...], is_kind) -> list[SubtitleTrack]:
    """Première piste du type voulu pour chaque langue, dans l'ordre des langues."""
    selected = []
    for language in languages:
        match = next((t for t in subtitles if t.language == language and is_kind(t)), None)
        if match:
            selected.append(match)
    return selected
