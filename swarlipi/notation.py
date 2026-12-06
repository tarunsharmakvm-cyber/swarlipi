"""Write detected notes as Indian sargam and Western notation.

Sargam letters (Bhatkhande style, in Roman letters):
    S r R g G m M P d D n N
lowercase r g d n are komal (flat), uppercase M is tivra (sharp) Ma.
A dot after a note means the lower octave (mandra), N.
An apostrophe means the upper octave (taar), S'.
A dash after a note holds it for another beat when you type sargam, S -.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

from .pitch import Note, Segmentation
from .ragas import RAGAS, SYMBOL_TO_STEP, SYMBOLS, match_ragas, match_western
from .schema import IntonationReport, PitchShare, Tonic, Transcription, TranscribedNote

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_ALIASES = {"DB": "C#", "EB": "D#", "GB": "F#", "AB": "G#", "BB": "A#"}
# Devanagari, with the Bhatkhande marks: a line below for komal, a line above for tivra.
DEVANAGARI = ["सा", "रे॒", "रे", "ग॒", "ग", "म", "म॑", "प", "ध॒", "ध", "नि॒", "नि"]
SWARA_NAMES = [
    "Sa", "komal Re", "Re", "komal Ga", "Ga", "Ma", "tivra Ma",
    "Pa", "komal Dha", "Dha", "komal Ni", "Ni",
]
ABC_NAMES = ["C", "^C", "D", "^D", "E", "F", "^F", "G", "^G", "A", "^A", "B"]


class NotationError(ValueError):
    """Bad user input, such as an unknown note name."""


def western_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def parse_note_name(name: str) -> int:
    """'C#', 'Db', 'c' -> pitch class 0..11."""
    key = name.strip().upper().replace("♯", "#").replace("♭", "B")
    key = FLAT_ALIASES.get(key, key)
    if key not in NOTE_NAMES:
        raise NotationError(f"Unknown note name {name!r}. Use C, C#, D, ... B (or Db, Eb ...).")
    return NOTE_NAMES.index(key)


# ---------------------------------------------------------------- tonic


def pitch_class_weights(notes: Sequence[Note]) -> Dict[int, float]:
    weights: Dict[int, float] = defaultdict(float)
    for n in notes:
        weights[n.midi % 12] += n.duration
    return dict(weights)


def detect_tonic(notes: Sequence[Note]) -> Tuple[int, float]:
    """Guess Sa (pitch class) from the notes. Returns (pitch class, confidence 0..1).

    For every possible Sa, the sung notes are compared with each catalogue
    raga. Sa gets a bonus for being sung a lot, for being the last note and
    for having Pa or Ma above it, which is how most melodies settle. This is
    a heuristic: songs that end away from Sa can fool it, and the user can
    always set Sa by hand.
    """
    weights = pitch_class_weights(notes)
    if not weights:
        return 0, 0.0
    total = sum(weights.values())
    last = notes[-1].midi % 12
    scores = []
    for t in range(12):
        rel = {(pc - t) % 12: w / total for pc, w in weights.items()}
        fit = max(
            sum(w for s, w in rel.items() if s in r.swaras) - sum(w for s, w in rel.items() if s not in r.swaras)
            for r in RAGAS
        )
        score = fit + 0.5 * rel.get(0, 0.0) + 0.15 * (last == t) + 0.1 * max(rel.get(7, 0.0), rel.get(5, 0.0))
        scores.append(score)
    best = max(range(12), key=lambda t: scores[t])
    ordered = sorted(scores, reverse=True)
    confidence = max(0.0, min(1.0, (ordered[0] - ordered[1]) * 4))
    return best, round(confidence, 2)


# ---------------------------------------------------------------- sargam


def sargam_symbol(step: int, octave: int) -> str:
    base = SYMBOLS[step % 12]
    if octave < 0:
        return base + "." * (-octave)
    return base + "'" * octave


def sa_reference(notes: Sequence[Note], tonic_pc: int) -> int:
    """The MIDI number of middle-octave Sa: the Sa at or below the median note."""
    mids = sorted(n.midi for n in notes)
    median = mids[len(mids) // 2]
    return median - ((median - tonic_pc) % 12)


def estimate_tempo(notes: Sequence[Note]) -> int:
    """Beats per minute, treating the most typical note length as one beat."""
    if not notes:
        return 90
    durs = sorted(n.duration for n in notes)
    beat = durs[len(durs) // 2]
    bpm = 60.0 / max(beat, 0.05)
    while bpm > 180:
        bpm /= 2
    while bpm < 50:
        bpm *= 2
    return int(5 * round(bpm / 5))


def abc_pitch(midi: int) -> str:
    name = ABC_NAMES[midi % 12]
    octave = midi // 12 - 1
    acc, letter = name[:-1], name[-1]
    if octave >= 5:
        return acc + letter.lower() + "'" * (octave - 5)
    return acc + letter + "," * (4 - octave)


def abc_length(eighths: int) -> str:
    return "" if eighths == 1 else str(eighths)


def to_abc(notes: Sequence[TranscribedNote], bpm: int, title: str, rests: Sequence[int]) -> str:
    """ABC notation (abcnotation.com), which the web page draws as a staff.

    Rhythm is approximate: every length is rounded to the nearest eighth note
    and there are no bar lines, because the beat is guessed, not known.
    """
    body = []
    for note, rest in zip(notes, rests):
        if rest:
            body.append("z" + abc_length(rest))
        body.append(abc_pitch(note.midi) + abc_length(max(1, round(note.beats * 2))))
    lines = [" ".join(body[i : i + 12]) for i in range(0, len(body), 12)]
    header = [f"X:1", f"T:{title}", "M:none", "L:1/8", f"Q:1/4={bpm}", "K:C"]
    return "\n".join(header + lines) + "\n"


def transcribe(
    seg: Segmentation,
    sa: str = "auto",
    bpm: int = 0,
    title: str = "My melody",
) -> Transcription:
    """Turn detected notes into sargam, Western names, ABC and scale matches."""
    notes = seg.notes
    warnings: List[str] = []
    if not notes:
        raise NotationError(
            "No notes were found. Sing or hum a little louder and closer to the microphone, "
            "one note at a time, and avoid background music."
        )
    if len(notes) < 4:
        warnings.append("Only a few notes were found, so the scale and raga guesses are rough.")

    if sa and sa.lower() != "auto":
        tonic_pc, confidence, auto = parse_note_name(sa), 1.0, False
    else:
        tonic_pc, confidence = detect_tonic(notes)
        auto = True
        if confidence < 0.3:
            warnings.append(
                "Sa (the home note) was hard to pin down. If the sargam looks shifted, set Sa yourself."
            )
    sa_midi = sa_reference(notes, tonic_pc)
    bpm = bpm or estimate_tempo(notes)
    beat = 60.0 / bpm

    out: List[TranscribedNote] = []
    rests: List[int] = []
    prev_end: Optional[float] = None
    for n in notes:
        step = (n.midi - sa_midi) % 12
        octave = math.floor((n.midi - sa_midi) / 12)
        gap = 0.0 if prev_end is None else n.start - prev_end
        rests.append(round(gap / beat * 2) if gap > beat / 2 else 0)
        prev_end = n.start + n.duration
        out.append(
            TranscribedNote(
                start=n.start,
                duration=n.duration,
                beats=round(n.duration / beat, 2),
                midi=n.midi,
                western=western_name(n.midi),
                sargam=sargam_symbol(step, octave),
                swara=SWARA_NAMES[step],
                devanagari=DEVANAGARI[step] + ("." * -octave if octave < 0 else "'" * octave),
                cents=n.cents,
            )
        )

    # Phrases: a new line after a rest of a beat or more.
    phrases: List[List[str]] = [[]]
    for note, rest in zip(out, rests):
        if rest >= 2 and phrases[-1]:
            phrases.append([])
        hold = max(0, round(note.beats) - 1)
        phrases[-1].append(" ".join([note.sargam] + ["-"] * min(hold, 3)))
    sargam_lines = [" ".join(p) for p in phrases if p]

    weights: Dict[int, float] = defaultdict(float)
    for n in notes:
        weights[(n.midi - sa_midi) % 12] += n.duration
    total = sum(weights.values())
    shares = [
        PitchShare(sargam=SYMBOLS[s], swara=SWARA_NAMES[s], western=NOTE_NAMES[(s + tonic_pc) % 12],
                   share=round(w / total, 3))
        for s, w in sorted(weights.items())
    ]

    sustained = [n for n in out if n.duration >= 0.2]
    off = [n for n in sustained if abs(n.cents) > 25]
    intonation = IntonationReport(
        mean_abs_cents=round(sum(abs(n.cents) for n in sustained) / len(sustained), 1) if sustained else 0.0,
        sharp=sorted({n.sargam for n in off if n.cents > 0}),
        flat=sorted({n.sargam for n in off if n.cents < 0}),
    )

    return Transcription(
        title=title,
        tonic=Tonic(name=NOTE_NAMES[tonic_pc], western=western_name(sa_midi), midi=sa_midi, auto=auto,
                    confidence=confidence),
        tuning_offset_cents=round(seg.tuning_offset * 100, 1),
        tempo_bpm=bpm,
        notes=out,
        sargam_lines=sargam_lines,
        western_line=" ".join(n.western for n in out),
        abc=to_abc(out, bpm, title, rests),
        pitch_classes=shares,
        raga_candidates=match_ragas(weights),
        western_candidates=match_western(weights),
        intonation=intonation,
        warnings=warnings,
    )


# ---------------------------------------------------------------- typed sargam

_TOKEN = re.compile(r"^([SrRgGmMPdDnN])([.']*)$")


def parse_sargam(text: str, sa: str = "C", octave: int = 4, bpm: int = 90) -> Segmentation:
    """Typed sargam -> notes, one beat each; '-' holds the previous note one more beat.

    Example: "S R G m P - D N S' -". Commas and bar lines are ignored.
    Raises NotationError for unknown tokens.
    """
    try:
        sa_midi = 12 * (octave + 1) + parse_note_name(sa)
    except NotationError:
        raise
    beat = 60.0 / bpm
    notes: List[Note] = []
    t = 0.0
    for raw in re.split(r"[\s,|]+", text.strip()):
        if not raw:
            continue
        if raw in {"-", "—", "–"}:
            if notes:
                notes[-1].duration = round(notes[-1].duration + beat, 3)
                t += beat
            continue
        m = _TOKEN.match(raw.replace("’", "'"))
        if not m:
            raise NotationError(
                f"Did not understand {raw!r}. Use S r R g G m M P d D n N, a dot for the lower octave (N.), "
                "an apostrophe for the upper octave (S') and - to hold a note."
            )
        sym, marks = m.groups()
        shift = 12 * (marks.count("'") - marks.count("."))
        midi = sa_midi + SYMBOL_TO_STEP[sym] + shift
        notes.append(Note(start=round(t, 3), duration=round(beat, 3), midi=midi, cents=0.0,
                          freq=round(440 * 2 ** ((midi - 69) / 12), 2)))
        t += beat
    if not notes:
        raise NotationError("Type at least one swara, for example: S R G m P.")
    return Segmentation(notes, 0.0, round(t, 2))
