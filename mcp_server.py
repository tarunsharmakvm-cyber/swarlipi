"""Swarlipi as an MCP server.

Add it to Claude Desktop or Claude Code, then ask Claude things like
"Transcribe ~/Music/hum.wav into sargam" or
"Which raga is S R G P D S' D P G R S? Give me practice exercises."

Claude Code:     claude mcp add swarlipi -- python /path/to/swarlipi/mcp_server.py
Claude Desktop:  see README.md for the JSON config.

`transcribe_audio` and `match_ragas` run locally and need no API key. When the
host is Claude, it can explain the result itself; `explain_melody` asks the
Claude API for the full structured explanation with the swara check.
"""

from __future__ import annotations

from pathlib import Path

from mcp.server.mcpserver import MCPServer

from swarlipi import explainer
from swarlipi.notation import NotationError, parse_sargam, transcribe
from swarlipi.pitch import AudioError, pitch_track, read_wav, segment_notes
from swarlipi.ragas import RAGAS, SYMBOLS, find_raga
from swarlipi.samples import sample_info
from swarlipi.schema import Transcription

server = MCPServer(
    name="swarlipi",
    instructions=(
        "Tools to turn a hummed or played melody (WAV file) or typed sargam into Indian sargam and Western "
        "notation, match it against ragas and scales, and explain it. Sargam letters: S r R g G m M P d D n N "
        "(lowercase r g d n komal, capital M tivra), N. lower octave, S' upper octave, - holds a note. "
        "Sa is a note name such as C or C#, or 'auto' to detect it from audio."
    ),
)


def _load(path: str = "", sargam: str = "", sa: str = "auto", bpm: int = 0) -> Transcription:
    if path:
        p = Path(path).expanduser()
        if not p.is_file():
            raise AudioError(f"File not found: {p}")
        if p.suffix.lower() != ".wav":
            raise AudioError("Only WAV files are supported here. Convert with: ffmpeg -i input.m4a output.wav")
        samples, sr = read_wav(p)
        return transcribe(segment_notes(pitch_track(samples, sr)), sa=sa, bpm=bpm, title=p.stem)
    if sargam.strip():
        key = sa if sa.lower() != "auto" else "C"
        return transcribe(parse_sargam(sargam, key, bpm=bpm or 90), sa=key, bpm=bpm or 90, title="Typed sargam")
    raise NotationError("Give either a WAV file path or sargam text.")


@server.tool()
def transcribe_audio(path: str = "", sargam: str = "", sa: str = "auto", bpm: int = 0) -> str:
    """Write a melody as sargam and Western notation, with ABC notation and the closest ragas by note set.

    Runs locally, no API key needed.

    Args:
        path: Local path to a WAV recording of one voice or instrument.
        sargam: Typed sargam instead of a recording, e.g. "S R G m P - D N S'".
        sa: The tonic as a note name (C, C#, Db ...) or "auto" to detect it from audio.
        bpm: Tempo in beats per minute, or 0 to estimate it.
    """
    return explainer.transcription_to_markdown(_load(path, sargam, sa, bpm))


@server.tool()
def explain_melody(path: str = "", sargam: str = "", sa: str = "auto", language: str = "en") -> str:
    """Explain which raga or scale a melody sounds like, with practice tips and exercises (uses the Claude API).

    Args:
        path: Local path to a WAV recording.
        sargam: Typed sargam instead of a recording.
        sa: The tonic as a note name, or "auto".
        language: en, hi, hinglish, bn, ta, te or mr.
    """
    tr = _load(path, sargam, sa)
    expl = explainer.explain(tr, language)
    return explainer.explanation_to_markdown(expl, tr, explainer.verify_swaras(expl, tr))


@server.tool()
def raga_info(name: str) -> str:
    """Notes, aroha, avaroha, thaat, traditional time and Carnatic and Western equivalents of a raga in the catalogue.

    Args:
        name: Raga name, e.g. Yaman, Bhupali, Bhairavi (Carnatic names like Mohanam also work).
    """
    raga = find_raga(name)
    if not raga:
        return f"{name!r} is not in the catalogue. Known ragas: {', '.join(r.name for r in RAGAS)}."
    return (
        f"**{raga.name}** ({raga.thaat} thaat)\n"
        f"- Swaras: {' '.join(SYMBOLS[s] for s in sorted(raga.swaras))}\n"
        f"- Aroha: {raga.aroha}\n- Avaroha: {raga.avaroha}\n"
        f"- Traditional time: {raga.time}\n"
        f"- Carnatic: {raga.carnatic or '-'}\n- Western: {raga.western or '-'}\n"
        f"- Notes: {raga.notes}"
    )


@server.resource("swarlipi://samples/{sample_id}")
def sample(sample_id: str) -> str:
    """A built-in sample melody as sargam: yaman_phrase, bhupali_phrase, bhairavi_phrase or twinkle."""
    m = sample_info(sample_id)
    return f"{m['title']} (Sa = {m['sa']}, {m['bpm']} bpm)\n{m['sargam']}"


@server.prompt()
def teach_me_this_tune(path: str, language: str = "en") -> str:
    """Transcribe a recording and turn it into a short practice lesson."""
    return (
        f"Use transcribe_audio on {path}. Then, in {language}, tell me which raga or scale it sounds like, "
        "show the sargam, and give me a 10 minute practice routine built on it."
    )


if __name__ == "__main__":
    server.run()
