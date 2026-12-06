import numpy as np
import pytest

from swarlipi.pitch import (
    AudioError, frame_size, hz_to_midi, pitch_track, read_wav, segment_notes, synthesize, tuning_offset, write_wav, yin,
)


@pytest.mark.parametrize("freq", [82.4, 146.8, 220.0, 440.0, 987.8])
def test_yin_finds_pure_and_rich_tones(freq):
    sr = 22050
    t = np.arange(frame_size(sr)) / sr
    tone = 0.5 * np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t)
    assert yin(tone, sr) == pytest.approx(freq, rel=0.005)


def test_silence_and_noise_are_unvoiced():
    sr = 22050
    assert yin(np.zeros(1024), sr) is None
    rng = np.random.default_rng(0)
    assert yin(rng.normal(0, 0.3, 1024), sr) is None


def test_scale_is_segmented_into_notes():
    melody = [(60, 0.4), (62, 0.4), (64, 0.4), (65, 0.4), (67, 0.8), (72, 0.4), (48, 0.4)]
    seg = segment_notes(pitch_track(synthesize(melody), 22050))
    assert [n.midi for n in seg.notes] == [m for m, _ in melody]
    assert seg.notes[4].duration == pytest.approx(0.8, abs=0.06)
    assert all(abs(n.cents) < 5 for n in seg.notes)


def test_singer_off_a440_still_gets_clean_notes():
    # The whole melody is 35 cents sharp, like someone humming without a reference.
    melody = [(m + 0.35, 0.4) for m in (62, 64, 66, 69, 71, 74)]
    seg = segment_notes(pitch_track(synthesize(melody), 22050))
    assert [n.midi for n in seg.notes] == [62, 64, 66, 69, 71, 74]
    assert seg.tuning_offset == pytest.approx(0.35, abs=0.03)


def test_out_of_tune_note_is_measured_against_own_tuning():
    melody = [(60, 0.5), (62, 0.5), (64.3, 0.5), (65, 0.5), (67, 0.5), (60, 0.5)]
    seg = segment_notes(pitch_track(synthesize(melody), 22050))
    ga = [n for n in seg.notes if n.midi == 64][0]
    assert ga.cents > 20


def test_short_blips_are_dropped():
    frames = [(i * 0.01, 220.0) for i in range(30)] + [(0.30, 600.0), (0.31, 600.0)] + [
        (0.32 + i * 0.01, 220.0) for i in range(30)
    ]
    seg = segment_notes(frames)
    assert len(seg.notes) == 1 and seg.notes[0].midi == 57


def test_empty_track():
    assert segment_notes([]).notes == []
    assert segment_notes([(0.0, None), (0.01, None)]).notes == []


def test_tuning_offset_wraps_around():
    assert tuning_offset([60.45, 61.55, 62.5]) == pytest.approx(0.5, abs=0.06) or tuning_offset(
        [60.45, 61.55, 62.5]
    ) == pytest.approx(-0.5, abs=0.06)
    assert hz_to_midi(440) == 69


def test_wav_roundtrip(tmp_path):
    sr = 16000
    data = synthesize([(69, 0.3)], sr=sr)
    path = tmp_path / "a.wav"
    write_wav(path, data, sr)
    back, sr2 = read_wav(path)
    assert sr2 == sr and np.allclose(back, data, atol=1e-3)


def test_bad_wav(tmp_path):
    path = tmp_path / "x.wav"
    path.write_bytes(b"not a wav")
    with pytest.raises(AudioError):
        read_wav(path)


def test_vibrato_and_noise_like_a_real_voice():
    """A voice with 5.5 Hz vibrato of +-30 cents and background hiss still reads as the right notes."""
    sr = 22050
    rng = np.random.default_rng(1)
    parts = []
    for midi in (57, 59, 61, 64, 66, 69):
        t = np.arange(int(sr * 0.5)) / sr
        cents = 30 * np.sin(2 * np.pi * 5.5 * t)
        freq = 440 * 2 ** ((midi + cents / 100 - 69) / 12)
        phase = 2 * np.pi * np.cumsum(freq) / sr
        parts += [0.4 * np.sin(phase) + 0.15 * np.sin(2 * phase), np.zeros(int(sr * 0.08))]
    audio = np.concatenate(parts) + rng.normal(0, 0.01, sum(len(p) for p in parts))
    seg = segment_notes(pitch_track(audio, sr))
    assert [n.midi for n in seg.notes] == [57, 59, 61, 64, 66, 69]
