"""Swarlipi web app: hum a tune, get sargam, Western notation and a raga explanation.

Run:  uvicorn app:app --reload
Demo: SWARLIPI_DEMO_MODE=1 uvicorn app:app   (no API key; example explanations)

The browser records the microphone and finds the pitch itself (static/pitch.js),
so audio never leaves the device. Only the pitch track (times and
frequencies) is sent here.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Literal, Optional, Tuple

import anthropic
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from swarlipi import explainer
from swarlipi.explainer import ExplainerError
from swarlipi.notation import NotationError, parse_sargam, transcribe
from swarlipi.pitch import segment_notes
from swarlipi.prompts import LANGUAGES
from swarlipi.samples import SAMPLES, example_explanation, sample_info, sample_transcription
from swarlipi.schema import ExplainResult, Transcription

STATIC = Path(__file__).resolve().parent / "static"
MAX_FRAMES = 20000  # about 4 minutes at the browser's frame rate


def demo_mode() -> bool:
    return os.environ.get("SWARLIPI_DEMO_MODE", "0").lower() in {"1", "true", "yes"}


app = FastAPI(title="Swarlipi")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class MelodyInput(BaseModel):
    """Exactly one of frames, sargam or sample_id."""

    frames: Optional[List[Tuple[float, Optional[float]]]] = Field(
        default=None, description="Pitch track from the browser: [time in s, frequency in Hz or null]."
    )
    sargam: Optional[str] = Field(default=None, max_length=4000)
    sample_id: Optional[str] = None
    sa: str = Field(default="auto", max_length=8, description="Sa as a note name, or 'auto'.")
    bpm: int = Field(default=0, ge=0, le=300)
    title: str = Field(default="My melody", max_length=120)


class ExplainInput(MelodyInput):
    lang: Literal["en", "hi", "hinglish", "bn", "ta", "te", "mr"] = "en"


def _transcribe(body: MelodyInput) -> Transcription:
    given = [x for x in (body.frames, body.sargam, body.sample_id) if x]
    if len(given) != 1:
        raise HTTPException(400, "Send a recording, typed sargam or a sample, one at a time.")
    try:
        if body.sample_id:
            return sample_transcription(body.sample_id)
        if body.sargam:
            sa = body.sa if body.sa.lower() != "auto" else "C"
            seg = parse_sargam(body.sargam, sa, bpm=body.bpm or 90)
            return transcribe(seg, sa=sa, bpm=body.bpm or 90, title=body.title)
        if len(body.frames) > MAX_FRAMES:
            raise HTTPException(413, "The recording is too long. Keep it under about three minutes.")
        return transcribe(segment_notes(body.frames), sa=body.sa, bpm=body.bpm, title=body.title)
    except (NotationError, KeyError) as exc:
        raise HTTPException(400, str(exc).strip("'\"")) from exc


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config():
    return {
        "demo": demo_mode(),
        "languages": LANGUAGES,
        "samples": [
            {k: sample_info(s)[k] for k in ("id", "title", "description", "sa", "bpm", "sargam")} for s in SAMPLES
        ],
    }


@app.post("/api/transcribe", response_model=Transcription)
def api_transcribe(body: MelodyInput):
    return _transcribe(body)


@app.post("/api/explain", response_model=ExplainResult)
def api_explain(body: ExplainInput):
    tr = _transcribe(body)
    if demo_mode():
        if not body.sample_id:
            raise HTTPException(
                400,
                "Demo mode only has example explanations for the built-in samples. "
                "Add an API key (see the README) to explain your own singing.",
            )
        expl = example_explanation(body.sample_id)
        return ExplainResult(
            transcription=tr, explanation=expl, checks=explainer.verify_swaras(expl, tr), demo=True,
            language="en",
            note="Demo mode: this is a pre-written example explanation." + (
                " Other languages need an API key." if body.lang != "en" else ""),
        )
    try:
        expl = explainer.explain(tr, body.lang)
    except ExplainerError as exc:
        raise HTTPException(502, str(exc)) from exc
    except anthropic.AuthenticationError as exc:
        raise HTTPException(503, "The Claude API key is missing or wrong. See the README to set it up.") from exc
    except anthropic.RateLimitError as exc:
        raise HTTPException(429, "Too many requests right now. Wait a minute and try again.") from exc
    except anthropic.APIStatusError as exc:
        raise HTTPException(502, f"The Claude API returned an error ({exc.status_code}). Please try again.") from exc
    except anthropic.APIConnectionError as exc:
        raise HTTPException(503, "Could not reach the Claude API. Check your internet connection.") from exc
    except TypeError as exc:  # the SDK raises this when no credentials are configured
        if "authentication" not in str(exc):
            raise
        raise HTTPException(503, "No Claude API credentials found. Run `ant auth login` or set ANTHROPIC_API_KEY.") from exc
    return ExplainResult(transcription=tr, explanation=expl, checks=explainer.verify_swaras(expl, tr), language=body.lang)
