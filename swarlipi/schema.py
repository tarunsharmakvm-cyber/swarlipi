"""Data shapes shared by the web app, the MCP server, the CLI and Claude.

`MusicExplanation` is sent to the Claude API as a JSON schema (structured
outputs), so Claude's answer always has exactly this shape. If you change it,
update static/app.js, `explanation_to_markdown` in explainer.py and the JSON
files in samples/explanations/.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------- transcription (no AI)


class Tonic(BaseModel):
    name: str  # pitch class, e.g. "C#"
    western: str  # middle-octave Sa with octave number, e.g. "C#4"
    midi: int
    auto: bool  # True if detected, False if the user set it
    confidence: float


class TranscribedNote(BaseModel):
    start: float
    duration: float
    beats: float
    midi: int
    western: str
    sargam: str
    swara: str
    devanagari: str
    cents: float


class PitchShare(BaseModel):
    sargam: str
    swara: str
    western: str
    share: float


class IntonationReport(BaseModel):
    mean_abs_cents: float
    sharp: List[str]
    flat: List[str]


class Transcription(BaseModel):
    title: str
    tonic: Tonic
    tuning_offset_cents: float
    tempo_bpm: int
    notes: List[TranscribedNote]
    sargam_lines: List[str]
    western_line: str
    abc: str
    pitch_classes: List[PitchShare]
    raga_candidates: List[dict]
    western_candidates: List[dict]
    intonation: IntonationReport
    warnings: List[str] = []


# ---------------------------------------------------------------- Claude's answer


class RagaGuess(BaseModel):
    name: str = Field(description="Raga name as commonly written in Hindustani music, e.g. 'Yaman'.")
    carnatic_equivalent: str = Field(description="Closest Carnatic raga or melakarta, or '' if none.")
    thaat: str
    fit: Literal["strong", "possible", "weak"]
    why: str = Field(description="Two or three sentences: which notes and phrases point to this raga.")
    swaras_heard: List[str] = Field(
        description="Sargam letters of this raga that actually appear in the detected notes, "
        "using only the letters S r R g G m M P d D n N."
    )
    swaras_not_heard: List[str] = Field(description="Sargam letters of this raga that the melody did not use.")


class WesternScale(BaseModel):
    name: str = Field(description="Scale or mode with its key, e.g. 'C major' or 'D Dorian'.")
    why: str


class Exercise(BaseModel):
    title: str
    sargam: str = Field(description="The exercise in the same sargam notation, e.g. \"S R G, R G m, G m P\".")
    how: str = Field(description="How to practise it: speed, how many times, what to listen for.")


class MusicExplanation(BaseModel):
    summary: str = Field(description="Three or four plain sentences about the melody for a beginner.")
    likely_ragas: List[RagaGuess] = Field(description="One to three ragas, most likely first.")
    western_scale: WesternScale
    mood_and_time: str = Field(description="Traditional mood (rasa) and time of day of the top raga, said as tradition.")
    intonation_feedback: str = Field(description="Kind, specific feedback on pitch accuracy from the report.")
    practice_tips: List[str] = Field(description="Three to five concrete tips.")
    exercises: List[Exercise] = Field(description="Two or three short exercises.")
    songs_to_explore: List[str] = Field(
        description="Up to three well-known compositions or bandishes in the top raga, only if you are sure."
    )
    caveats: List[str] = Field(description="What the detector or a short phrase cannot tell.")


class SwaraCheck(BaseModel):
    """Our own check of Claude's answer, not written by Claude."""

    raga: str
    ok: bool
    unheard_claims: List[str]


class ExplainResult(BaseModel):
    transcription: Transcription
    explanation: MusicExplanation
    checks: List[SwaraCheck]
    demo: bool = False
    language: str = "en"
    note: Optional[str] = None
