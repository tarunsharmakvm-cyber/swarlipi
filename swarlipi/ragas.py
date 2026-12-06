"""A small catalogue of ragas and Western scales, and a note-set matcher.

The matcher only compares which notes were sung and for how long. It does
not know about a raga's movement (chalan), its important notes (vadi and
samvadi) or its signature phrases (pakad), which is what really tells ragas
apart. Claude uses these candidates as a starting point and reasons about the
phrases itself, and is told the same limits.

Swaras are semitones above Sa: 0 S, 1 r (komal Re), 2 R, 3 g (komal Ga),
4 G, 5 m (shuddha Ma), 6 M (tivra Ma), 7 P, 8 d (komal Dha), 9 D,
10 n (komal Ni), 11 N.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Sequence

SYMBOLS = ["S", "r", "R", "g", "G", "m", "M", "P", "d", "D", "n", "N"]
SYMBOL_TO_STEP = {s: i for i, s in enumerate(SYMBOLS)}


def steps(text: str) -> FrozenSet[int]:
    return frozenset(SYMBOL_TO_STEP[s] for s in text.split())


@dataclass(frozen=True)
class Raga:
    name: str
    thaat: str
    swaras: FrozenSet[int]
    aroha: str
    avaroha: str
    time: str
    carnatic: str = ""
    western: str = ""
    notes: str = ""
    also: Sequence[str] = field(default_factory=tuple)


RAGAS: List[Raga] = [
    Raga("Bilawal", "Bilawal", steps("S R G m P D N"), "S R G m P D N S'", "S' N D P m G R S",
         "morning (traditionally)", "Shankarabharanam", "Major scale (Ionian)",
         "The Indian equivalent of the major scale; the basis of many film and folk tunes."),
    Raga("Yaman", "Kalyan", steps("S R G M P D N"), "N. R G M D N S'", "S' N D P M G R S",
         "early evening, first part of the night", "Kalyani", "Lydian mode",
         "Uses tivra Ma; Sa and Pa are often skipped going up. Common phrase: N. R G R S."),
    Raga("Bhupali", "Kalyan", steps("S R G P D"), "S R G P D S'", "S' D P G R S",
         "early evening, first part of the night", "Mohanam", "Major pentatonic",
         "Five notes, no Ma and no Ni. Calm and bright."),
    Raga("Durga", "Bilawal", steps("S R m P D"), "S R m P D S'", "S' D P m R S",
         "night", "Shuddha Saveri", "Pentatonic (suspended)",
         "Five notes, no Ga and no Ni."),
    Raga("Hamsadhwani", "Bilawal", steps("S R G P N"), "S R G P N S'", "S' N P G R S",
         "evening", "Hamsadhvani", "Pentatonic (major with Ni)",
         "Five notes, no Ma and no Dha. Borrowed from Carnatic music."),
    Raga("Khamaj", "Khamaj", steps("S R G m P D N n"), "S G m P D N S'", "S' n D P m G R S",
         "night", "Harikambhoji (scale)", "Mixolydian mode",
         "Shuddha Ni going up, komal Ni coming down. Light classical and thumri."),
    Raga("Desh", "Khamaj", steps("S R m P N n D G"), "S R m P N S'", "S' n D P m G R S",
         "night, monsoon", "", "Mixolydian flavour",
         "Going up skips Ga and Dha; coming down uses komal Ni. Associated with the rains."),
    Raga("Kafi", "Kafi", steps("S R g m P D n"), "S R g m P D n S'", "S' n D P m g R S",
         "night, spring (Holi songs)", "Kharaharapriya", "Dorian mode",
         "Komal Ga and komal Ni. Folk, Holi songs and thumri."),
    Raga("Bageshree", "Kafi", steps("S R g m P D n"), "S g m D n S'", "S' n D m P D m g R S",
         "late night", "", "Dorian flavour",
         "Pa is used sparingly or skipped; Ma is the resting note."),
    Raga("Shivranjani", "Kafi", steps("S R g P D"), "S R g P D S'", "S' D P g R S",
         "night", "Shivaranjani", "Minor-major pentatonic",
         "Five notes with komal Ga. Popular in film songs for sad moods."),
    Raga("Asavari", "Asavari", steps("S R g m P d n"), "S R m P d S'", "S' n d P m g R S",
         "late morning", "Natabhairavi", "Natural minor (Aeolian)",
         "Going up skips Ga and Ni."),
    Raga("Malkauns", "Bhairavi", steps("S g m d n"), "S g m d n S'", "S' n d m g S",
         "late night", "Hindolam", "Minor pentatonic (no fifth)",
         "Five notes, no Re and no Pa. Deep and meditative."),
    Raga("Bhairavi", "Bhairavi", steps("S r g m P d n"), "S r g m P d n S'", "S' n d P m g r S",
         "morning (traditionally), often sung to close a concert", "Hanumatodi (scale)", "Phrygian mode",
         "All four of r g d n are komal."),
    Raga("Bhairav", "Bhairav", steps("S r G m P d N"), "S r G m P d N S'", "S' N d P m G r S",
         "dawn", "Mayamalavagowla", "Double harmonic major",
         "Komal Re and komal Dha with a slow oscillation (andolan) on them."),
    Raga("Todi", "Todi", steps("S r g M P d N"), "S r g M d N S'", "S' N d P M g r S",
         "late morning", "Shubhapantuvarali", "",
         "Komal r g d with tivra Ma; Pa is weak."),
    Raga("Poorvi", "Poorvi", steps("S r G M P d N"), "S r G M P d N S'", "S' N d P M G r S",
         "sunset", "Kamavardhini", "",
         "Komal Re and Dha, tivra Ma (sometimes both Ma)."),
    Raga("Marwa", "Marwa", steps("S r G M D N"), "N. r G M D N S'", "S' N D M G r S",
         "sunset", "", "",
         "No Pa. Komal Re and tivra Ma, Sa is lightly touched."),
]


@dataclass(frozen=True)
class Scale:
    name: str
    steps: FrozenSet[int]


WESTERN_SCALES: List[Scale] = [
    Scale("Major (Ionian)", steps("S R G m P D N")),
    Scale("Natural minor (Aeolian)", steps("S R g m P d n")),
    Scale("Harmonic minor", steps("S R g m P d N")),
    Scale("Dorian", steps("S R g m P D n")),
    Scale("Mixolydian", steps("S R G m P D n")),
    Scale("Lydian", steps("S R G M P D N")),
    Scale("Phrygian", steps("S r g m P d n")),
    Scale("Major pentatonic", steps("S R G P D")),
    Scale("Minor pentatonic", steps("S g m P n")),
    Scale("Blues", steps("S g m M P n")),
]


def _score(weights: Dict[int, float], scale: FrozenSet[int]) -> float:
    """1.0 means every sung note is in the scale and every scale note was sung.

    Precision (time spent on in-scale notes) counts more than coverage,
    because a short phrase rarely uses all the notes of a raga.
    """
    total = sum(weights.values()) or 1.0
    inside = sum(w for s, w in weights.items() if s in scale) / total
    heard = {s for s, w in weights.items() if w / total >= 0.02}
    coverage = len(heard & scale) / len(scale)
    extra = len(heard - scale)
    return round(0.65 * inside + 0.35 * coverage - 0.05 * extra, 4)


def match_ragas(weights: Dict[int, float], limit: int = 5) -> List[dict]:
    """Rank catalogue ragas against the time spent on each swara (step -> seconds)."""
    total = sum(weights.values()) or 1.0
    heard = {s for s, w in weights.items() if w / total >= 0.02}
    ranked = []
    for raga in RAGAS:
        ranked.append(
            {
                "name": raga.name,
                "thaat": raga.thaat,
                "score": _score(weights, raga.swaras),
                "matched": [SYMBOLS[s] for s in sorted(heard & raga.swaras)],
                "not_heard": [SYMBOLS[s] for s in sorted(raga.swaras - heard)],
                "outside_raga": [SYMBOLS[s] for s in sorted(heard - raga.swaras)],
                "aroha": raga.aroha,
                "avaroha": raga.avaroha,
                "time": raga.time,
                "carnatic": raga.carnatic,
                "western": raga.western,
                "notes": raga.notes,
            }
        )
    # Prefer the raga with fewer unheard notes when scores tie (simpler explanation).
    ranked.sort(key=lambda r: (-r["score"], len(r["not_heard"])))
    return ranked[:limit]


def match_western(weights: Dict[int, float], limit: int = 3) -> List[dict]:
    ranked = [{"name": s.name, "score": _score(weights, s.steps)} for s in WESTERN_SCALES]
    ranked.sort(key=lambda r: -r["score"])
    return ranked[:limit]


def find_raga(name: str) -> Raga | None:
    key = name.strip().lower()
    for raga in RAGAS:
        if raga.name.lower() == key or raga.carnatic.lower().split(" (")[0] == key:
            return raga
    return None
