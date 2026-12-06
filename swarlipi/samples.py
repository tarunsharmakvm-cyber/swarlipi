"""Built-in example melodies and their example explanations (for demo mode).

The melodies are short phrases written for this project in the style of each
raga, plus the traditional nursery tune "Twinkle Twinkle Little Star"
(18th century, public domain).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict

from .notation import parse_sargam, transcribe
from .schema import MusicExplanation, Transcription

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


@lru_cache(maxsize=1)
def _melodies() -> Dict[str, dict]:
    data = json.loads((SAMPLES_DIR / "melodies.json").read_text(encoding="utf-8"))
    return {m["id"]: m for m in data}


SAMPLES = list(_melodies())


def sample_info(sample_id: str) -> dict:
    try:
        return _melodies()[sample_id]
    except KeyError:
        raise KeyError(f"Unknown sample {sample_id!r}. Choose one of: {', '.join(SAMPLES)}") from None


def sample_transcription(sample_id: str) -> Transcription:
    m = sample_info(sample_id)
    seg = parse_sargam(m["sargam"], m["sa"], bpm=m["bpm"])
    return transcribe(seg, sa=m["sa"], bpm=m["bpm"], title=m["title"])


def example_explanation(sample_id: str) -> MusicExplanation:
    sample_info(sample_id)
    path = SAMPLES_DIR / "explanations" / f"{sample_id}.en.json"
    return MusicExplanation.model_validate_json(path.read_text(encoding="utf-8"))
