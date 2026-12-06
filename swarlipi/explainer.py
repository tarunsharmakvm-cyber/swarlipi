"""Ask Claude to explain a transcribed melody, then check the answer."""

from __future__ import annotations

import json
import os
import re
from typing import List

import anthropic

from .prompts import EXPLAIN_SYSTEM, language_instruction
from .ragas import SYMBOLS
from .schema import MusicExplanation, SwaraCheck, Transcription

MODEL = os.environ.get("SWARLIPI_MODEL", "claude-opus-5-5")
# If a safety classifier declines a request, the API retries it on a
# suitable fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ExplainerError(Exception):
    """A problem worth showing to the user as-is."""


def _client() -> anthropic.Anthropic:
    # Credentials come from ANTHROPIC_API_KEY or an `ant auth login` profile.
    return anthropic.Anthropic()


def describe(tr: Transcription) -> str:
    """The transcription as compact text for Claude. Audio is never sent."""
    lines = [
        f"Title: {tr.title}",
        f"Sa (tonic): {tr.tonic.western} ({'detected automatically, confidence ' + str(tr.tonic.confidence) if tr.tonic.auto else 'set by the student'})",
        f"Tempo used for note lengths: {tr.tempo_bpm} beats per minute (estimated)",
        f"Singer's tuning: {tr.tuning_offset_cents:+.0f} cents from A440",
        "",
        "Sargam, phrase by phrase (- holds a note for another beat):",
        *[f"  {line}" for line in tr.sargam_lines],
        "",
        "Notes in order (sargam / Western / beats / cents off):",
        "  " + ", ".join(f"{n.sargam}/{n.western}/{n.beats:g}/{n.cents:+.0f}" for n in tr.notes),
        "",
        "Share of time on each swara:",
        "  " + ", ".join(f"{p.sargam} ({p.western}) {p.share:.0%}" for p in tr.pitch_classes),
        "",
        "Intonation report (sustained notes): mean "
        f"{tr.intonation.mean_abs_cents} cents off; sharp: {', '.join(tr.intonation.sharp) or 'none'}; "
        f"flat: {', '.join(tr.intonation.flat) or 'none'}",
        "",
        "Candidate ragas from the note-set matcher (score 0..1):",
    ]
    for r in tr.raga_candidates:
        lines.append(
            f"  {r['name']} ({r['thaat']} thaat, Carnatic {r['carnatic'] or '-'}): score {r['score']}, "
            f"shared {' '.join(r['matched']) or '-'}, raga notes not sung {' '.join(r['not_heard']) or '-'}, "
            f"sung notes outside the raga {' '.join(r['outside_raga']) or '-'}; aroha {r['aroha']}, avaroha {r['avaroha']}"
        )
    lines.append("Candidate Western scales: " + ", ".join(f"{s['name']} ({s['score']})" for s in tr.western_candidates))
    if tr.warnings:
        lines.append("Detector warnings: " + " ".join(tr.warnings))
    return "\n".join(lines)


def _check_stop(message) -> None:
    if message.stop_reason == "refusal":
        reason = getattr(message.stop_details, "explanation", None) if message.stop_details else None
        raise ExplainerError("Claude could not explain this melody." + (f" {reason}" if reason else ""))
    if message.stop_reason == "max_tokens":
        raise ExplainerError("The explanation was too long and got cut off. Please try again.")


def explain(tr: Transcription, lang: str = "en", client=None) -> MusicExplanation:
    """Explain the raga or scale of a transcription, with practice tips."""
    client = client or _client()
    content = [
        {"type": "text", "text": describe(tr)},
        {"type": "text", "text": "Explain what I sang and how I can practise it. " + language_instruction(lang)},
    ]
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=16000,
        system=EXPLAIN_SYSTEM,
        thinking={"type": "adaptive"},
        output_config={"effort": "medium"},
        output_format=MusicExplanation,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        messages=[{"role": "user", "content": content}],
    ) as stream:
        message = stream.get_final_message()
    _check_stop(message)
    parsed = message.parsed_output
    if parsed is None:
        raise ExplainerError("Claude's answer could not be read. Please try again.")
    return parsed


def _letters(items: List[str]) -> List[str]:
    """Normalise "Ma (m)", "m'", "tivra M" style entries to bare sargam letters."""
    out = []
    for item in items:
        found = re.findall(r"(?<![A-Za-z])([SrRgGmMPdDnN])(?![a-z])", item)
        out.extend(found[:1] if found else [item.strip()])
    return out


def verify_swaras(expl: MusicExplanation, tr: Transcription) -> List[SwaraCheck]:
    """Every swara Claude says it heard must really be in the detected notes.

    This keeps the explanation honest about the melody: if Claude claims the
    student sang tivra Ma but the detector never saw it, the page says so.
    """
    sung = {p.sargam for p in tr.pitch_classes}
    checks = []
    for guess in expl.likely_ragas:
        claims = _letters(guess.swaras_heard)
        bad = [c for c in claims if c not in sung or c not in SYMBOLS]
        checks.append(SwaraCheck(raga=guess.name, ok=not bad, unheard_claims=sorted(set(bad))))
    return checks


def explanation_to_markdown(expl: MusicExplanation, tr: Transcription, checks: List[SwaraCheck]) -> str:
    out = [
        f"## {tr.title}",
        f"**Sa:** {tr.tonic.western}{' (detected)' if tr.tonic.auto else ''} · **Tempo:** about {tr.tempo_bpm} bpm",
        "",
        "**Sargam**",
        "```",
        *tr.sargam_lines,
        "```",
        f"**Western:** {tr.western_line}",
        "",
        expl.summary,
        "",
        "### Likely ragas",
    ]
    by_name = {c.raga: c for c in checks}
    for g in expl.likely_ragas:
        check = by_name.get(g.name)
        badge = ""
        if check:
            badge = " ✓ notes checked" if check.ok else f" ⚠ not in your notes: {' '.join(check.unheard_claims)}"
        carnatic = f", Carnatic: {g.carnatic_equivalent}" if g.carnatic_equivalent else ""
        out.append(f"- **{g.name}** ({g.thaat} thaat{carnatic}), {g.fit} fit{badge}. {g.why}")
    out += [
        "",
        f"**Western scale:** {expl.western_scale.name}. {expl.western_scale.why}",
        f"**Mood and time:** {expl.mood_and_time}",
        f"**Intonation:** {expl.intonation_feedback}",
        "",
        "### Practice",
        *[f"- {t}" for t in expl.practice_tips],
        "",
        *[f"**{e.title}:** `{e.sargam}`. {e.how}" for e in expl.exercises],
    ]
    if expl.songs_to_explore:
        out += ["", "**Songs to explore:** " + "; ".join(expl.songs_to_explore)]
    if expl.caveats:
        out += ["", "**Keep in mind:**", *[f"- {c}" for c in expl.caveats]]
    out += ["", "<details><summary>ABC notation</summary>", "", "```", tr.abc.strip(), "```", "</details>"]
    return "\n".join(out)


def transcription_to_markdown(tr: Transcription) -> str:
    top = tr.raga_candidates[:3]
    lines = [
        f"## {tr.title}",
        f"**Sa:** {tr.tonic.western}{' (detected, confidence ' + str(tr.tonic.confidence) + ')' if tr.tonic.auto else ''}"
        f" · **Tempo:** about {tr.tempo_bpm} bpm · **Tuning:** {tr.tuning_offset_cents:+.0f} cents from A440",
        "",
        "**Sargam**",
        "```",
        *tr.sargam_lines,
        "```",
        f"**Western:** {tr.western_line}",
        "",
        "**Notes used:** " + ", ".join(f"{p.sargam} ({p.western}) {p.share:.0%}" for p in tr.pitch_classes),
        "**Closest ragas by notes alone:** "
        + "; ".join(f"{r['name']} {r['score']:.2f}" + (f" (missing {' '.join(r['not_heard'])})" if r['not_heard'] else "") for r in top),
        "**Closest Western scales:** " + ", ".join(f"{s['name']} {s['score']:.2f}" for s in tr.western_candidates),
        f"**Intonation:** {tr.intonation.mean_abs_cents} cents off on average"
        + (f"; sharp: {' '.join(tr.intonation.sharp)}" if tr.intonation.sharp else "")
        + (f"; flat: {' '.join(tr.intonation.flat)}" if tr.intonation.flat else ""),
        "",
        "```abc",
        tr.abc.strip(),
        "```",
    ]
    if tr.warnings:
        lines += ["", *[f"> {w}" for w in tr.warnings]]
    return "\n".join(lines)


def dump(obj) -> str:
    return json.dumps(obj.model_dump(), ensure_ascii=False, indent=2)
