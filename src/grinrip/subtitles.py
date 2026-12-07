"""Sélection des pistes de sous-titres, dont les sous-titres forcés.

Sous-titres forcés : quand un personnage parle une autre langue que celle de la
piste audio, le DVD affiche automatiquement la traduction, même sous-titres
désactivés. Sur le DVD, ce sont des images marquées « forcées » dans la piste de
sous-titres de la langue audio. Pour garder ce fonctionnement, on ajoute pour
chaque langue audio conservée une piste ne contenant que ces images ; celle de la
VO est activée par défaut, pour s'afficher d'elle-même avec la piste audio par défaut.

Logique pure : aucun appel externe.
"""

from dataclasses import dataclass

from grinrip.scan import SubtitleTrack


@dataclass(frozen=True)
class SubtitleOutput:
    """Une piste de sous-titres du fichier produit."""

    source: SubtitleTrack
    forced_only: bool = False  # ne garder que les images marquées « forcées »
    default: bool = False  # affichée automatiquement à la lecture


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
                outputs.append(SubtitleOutput(source, forced_only=True, default=position == 0))
    return outputs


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
