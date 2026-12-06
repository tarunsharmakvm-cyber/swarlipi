"""Find the pitch of a recording and split it into notes.

The browser does the same YIN pitch detection in JavaScript (static/pitch.js)
and sends the pitch track here, so `segment_notes` is the single place where
a pitch track becomes notes. `pitch_track` lets the CLI, the MCP server and
the tests work straight from a WAV file.

YIN: de Cheveigné and Kawahara, "YIN, a fundamental frequency estimator for
speech and music", JASA 2002.
"""

from __future__ import annotations

import math
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np

FMIN = 65.0  # about C2, below a low male voice
FMAX = 1400.0  # about F6, above a flute's middle register
SILENCE_RMS = 0.01

Frame = Tuple[float, Optional[float]]  # (time in seconds, frequency in Hz or None)


@dataclass
class Note:
    start: float  # seconds
    duration: float  # seconds
    midi: int  # semitone on the singer's own tuning grid (see `tuning_offset`)
    cents: float  # how far the sung pitch was from that semitone, -50..50
    freq: float  # median sung frequency in Hz


@dataclass
class Segmentation:
    notes: List[Note]
    tuning_offset: float  # semitones between the singer's grid and A440, -0.5..0.5
    voiced_seconds: float


class AudioError(Exception):
    """A problem with the audio worth showing to the user."""


def hz_to_midi(freq: float) -> float:
    return 69.0 + 12.0 * math.log2(freq / 440.0)


def midi_to_hz(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


# ---------------------------------------------------------------- YIN


def yin(frame: np.ndarray, sr: int, fmin: float = FMIN, fmax: float = FMAX, threshold: float = 0.15) -> Optional[float]:
    """The fundamental frequency of one frame in Hz, or None if it is unvoiced."""
    x = np.asarray(frame, dtype=np.float64)
    if x.size < 64 or np.sqrt(np.mean(x * x)) < SILENCE_RMS:
        return None
    w = x.size // 2
    tau_min = max(2, int(sr / fmax))
    tau_max = min(w, int(sr / fmin) + 1)
    if tau_max <= tau_min + 2:
        return None

    # Difference function d(tau) = sum_j (x[j] - x[j+tau])^2 for j < w,
    # computed with an FFT cross-correlation instead of a double loop.
    n = 1 << int(math.ceil(math.log2(x.size + w)))
    corr = np.fft.irfft(np.fft.rfft(x, n) * np.conj(np.fft.rfft(x[:w], n)), n)[:tau_max]
    sq = np.concatenate(([0.0], np.cumsum(x * x)))
    energy0 = sq[w]
    energy_tau = sq[np.arange(tau_max) + w] - sq[np.arange(tau_max)]
    d = energy0 + energy_tau - 2.0 * corr
    d[0] = 0.0

    # Cumulative mean normalised difference.
    cmnd = np.ones(tau_max)
    running = np.cumsum(d[1:])
    with np.errstate(divide="ignore", invalid="ignore"):
        cmnd[1:] = np.where(running > 0, d[1:] * np.arange(1, tau_max) / running, 1.0)

    tau = None
    for t in range(tau_min, tau_max - 1):
        if cmnd[t] < threshold:
            while t + 1 < tau_max - 1 and cmnd[t + 1] < cmnd[t]:
                t += 1
            tau = t
            break
    if tau is None:
        return None

    # Parabolic interpolation around the minimum for sub-sample accuracy.
    a, b, c = cmnd[tau - 1], cmnd[tau], cmnd[tau + 1]
    denom = a - 2 * b + c
    shift = 0.5 * (a - c) / denom if denom != 0 else 0.0
    freq = sr / (tau + shift)
    return freq if fmin <= freq <= fmax else None


def frame_size(sr: int) -> int:
    """About 46 ms: long enough for two periods of the lowest note."""
    return 1 << int(round(math.log2(sr * 0.046)))


def pitch_track(samples: np.ndarray, sr: int, hop_seconds: float = 0.0116) -> List[Frame]:
    """Run YIN over a mono signal. Returns (time, Hz or None) every hop."""
    size = frame_size(sr)
    hop = max(1, int(sr * hop_seconds))
    frames: List[Frame] = []
    for start in range(0, max(0, len(samples) - size) + 1, hop):
        frames.append((start / sr, yin(samples[start : start + size], sr)))
    return frames


def read_wav(path: str | Path) -> Tuple[np.ndarray, int]:
    """Read a PCM WAV file as mono float samples in -1..1."""
    try:
        with wave.open(str(path), "rb") as wf:
            sr = wf.getframerate()
            width = wf.getsampwidth()
            channels = wf.getnchannels()
            raw = wf.readframes(wf.getnframes())
    except (wave.Error, EOFError) as exc:
        raise AudioError(f"Could not read {Path(path).name} as a WAV file ({exc}). Convert it to 16-bit PCM WAV.") from exc
    if width == 1:
        data = (np.frombuffer(raw, np.uint8).astype(np.float64) - 128) / 128
    elif width == 2:
        data = np.frombuffer(raw, "<i2").astype(np.float64) / 32768
    elif width == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        ints = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        ints = np.where(ints & 0x800000, ints - 0x1000000, ints)
        data = ints.astype(np.float64) / 8388608
    elif width == 4:
        data = np.frombuffer(raw, "<i4").astype(np.float64) / 2147483648
    else:
        raise AudioError(f"Unsupported WAV sample width: {width * 8} bits.")
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, sr


def write_wav(path: str | Path, samples: np.ndarray, sr: int) -> None:
    """Write mono float samples as a 16-bit WAV (used for samples and tests)."""
    ints = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(ints.tobytes())


def synthesize(notes: Sequence[Tuple[float, float]], sr: int = 22050, gap: float = 0.06) -> np.ndarray:
    """A simple sung-like tone for each (midi, seconds). Used for demos and tests."""
    out = []
    for midi, seconds in notes:
        n = int(sr * seconds)
        t = np.arange(n) / sr
        f = midi_to_hz(midi)
        tone = 0.5 * np.sin(2 * np.pi * f * t) + 0.2 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t)
        env = np.minimum(1.0, np.minimum(t / 0.02, (seconds - t) / 0.03).clip(0))
        out.append(0.6 * tone * env)
        out.append(np.zeros(int(sr * gap)))
    return np.concatenate(out) if out else np.zeros(0)


# ---------------------------------------------------------------- notes


def _median_filter(values: List[float], width: int = 5) -> List[float]:
    half = width // 2
    return [float(np.median(values[max(0, i - half) : i + half + 1])) for i in range(len(values))]


def tuning_offset(midis: Sequence[float]) -> float:
    """How far the singer's notes sit from the A440 semitone grid, in semitones.

    People humming without an instrument rarely land on A440. A circular mean
    of the fractional parts finds their own grid, so a whole song sung 30
    cents flat still reads as clean notes instead of flipping between two.
    """
    if not midis:
        return 0.0
    angles = 2 * np.pi * np.asarray(midis)
    return float(math.atan2(np.mean(np.sin(angles)), np.mean(np.cos(angles))) / (2 * np.pi))


def segment_notes(
    frames: Sequence[Frame],
    min_note: float = 0.07,
    hysteresis: float = 0.65,
    merge_gap: float = 0.035,
) -> Segmentation:
    """Turn a pitch track into notes.

    Frames are smoothed with a median filter, then grouped while the pitch
    stays within `hysteresis` semitones of the current note. Very short blips
    are dropped, and the same note split by a short dropout is joined again.
    """
    frames = sorted((float(t), f) for t, f in frames)
    if len(frames) < 2:
        return Segmentation([], 0.0, 0.0)
    hop = float(np.median(np.diff([t for t, _ in frames]))) or 0.01

    voiced = [(t, hz_to_midi(f)) for t, f in frames if f and FMIN <= f <= FMAX]
    if not voiced:
        return Segmentation([], 0.0, 0.0)
    offset = tuning_offset([m for _, m in voiced])

    # Split into runs of consecutive voiced frames, then median-filter each run.
    runs: List[List[Tuple[float, float]]] = [[voiced[0]]]
    for prev, cur in zip(voiced, voiced[1:]):
        if cur[0] - prev[0] > 1.6 * hop:
            runs.append([])
        runs[-1].append(cur)

    raw: List[Tuple[float, float, int, List[float]]] = []  # start, end, midi, adjusted values
    for run in runs:
        smooth = _median_filter([m - offset for _, m in run])
        times = [t for t, _ in run]
        start, center, values = times[0], round(smooth[0]), [smooth[0]]
        for t, m in zip(times[1:], smooth[1:]):
            if abs(m - center) < hysteresis:
                values.append(m)
                # Re-centre on the running median so slow glides settle on the right note.
                center = round(float(np.median(values)))
            else:
                raw.append((start, t, center, values))
                start, center, values = t, round(m), [m]
        raw.append((start, times[-1] + hop, center, values))

    notes: List[Note] = []
    for start, end, center, values in raw:
        if end - start < min_note:
            continue
        if notes and notes[-1].midi == center and start - (notes[-1].start + notes[-1].duration) < merge_gap:
            prev = notes[-1]
            prev.duration = end - prev.start
            continue
        med = float(np.median(values))
        notes.append(
            Note(
                start=round(start, 3),
                duration=round(end - start, 3),
                midi=int(center),
                cents=round((med - center) * 100, 1),
                freq=round(midi_to_hz(med + offset), 2),
            )
        )
    for n in notes:
        n.duration = round(n.duration, 3)
    return Segmentation(notes, round(offset, 4), round(len(voiced) * hop, 2))
