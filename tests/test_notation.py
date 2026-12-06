import pytest

from swarlipi.notation import (
    NotationError, abc_pitch, detect_tonic, parse_note_name, parse_sargam, sargam_symbol, transcribe, western_name,
)
from swarlipi.pitch import pitch_track, segment_notes, synthesize
from swarlipi.samples import SAMPLES, sample_info, sample_transcription


def test_note_names():
    assert parse_note_name("c#") == 1 and parse_note_name("Db") == 1 and parse_note_name("B♭") == 10
    with pytest.raises(NotationError):
        parse_note_name("H")
    assert western_name(60) == "C4" and western_name(61) == "C#4"


def test_sargam_symbols_and_octaves():
    assert sargam_symbol(0, 0) == "S" and sargam_symbol(6, 0) == "M" and sargam_symbol(1, 0) == "r"
    assert sargam_symbol(11, -1) == "N." and sargam_symbol(0, 1) == "S'"


def test_abc_pitches():
    assert abc_pitch(60) == "C" and abc_pitch(72) == "c" and abc_pitch(84) == "c'"
    assert abc_pitch(59) == "B," and abc_pitch(66) == "^F"


def test_parse_sargam_holds_and_octaves():
    seg = parse_sargam("N. S R - S'", "C", bpm=60)
    assert [n.midi for n in seg.notes] == [59, 60, 62, 72]
    assert seg.notes[2].duration == pytest.approx(2.0)


def test_parse_sargam_rejects_unknown():
    with pytest.raises(NotationError):
        parse_sargam("S R X")
    with pytest.raises(NotationError):
        parse_sargam("  ")


@pytest.mark.parametrize("sample_id", SAMPLES)
def test_typed_samples_round_trip(sample_id):
    m = sample_info(sample_id)
    tr = sample_transcription(sample_id)
    assert " ".join(tr.sargam_lines).split() == m["sargam"].split()
    assert tr.tonic.name == m["sa"] and not tr.tonic.auto


@pytest.mark.parametrize("sample_id", SAMPLES)
def test_tonic_detected_from_sung_sample(sample_id):
    """Synthesise each sample, run it through the detector and find Sa without help."""
    m = sample_info(sample_id)
    seg = parse_sargam(m["sargam"], m["sa"], bpm=m["bpm"])
    audio = synthesize([(n.midi, n.duration) for n in seg.notes])
    tr = transcribe(segment_notes(pitch_track(audio, 22050)))
    assert tr.tonic.name == m["sa"]
    assert [n.midi for n in tr.notes] == [n.midi for n in seg.notes]


def test_detect_tonic_major_scale_ending_on_sa():
    seg = parse_sargam("S R G m P D N S' N D P m G R S -", "G")
    pc, conf = detect_tonic(seg.notes)
    assert pc == 7 and conf > 0


def test_transcription_fields():
    tr = transcribe(parse_sargam("S R G m P - D N S' -", "D", bpm=90), sa="D", bpm=90, title="Test")
    assert tr.western_line.split()[:3] == ["D4", "E4", "F#4"]
    assert tr.abc.startswith("X:1\nT:Test\n") and "Q:1/4=90" in tr.abc
    assert "A4" in tr.abc  # Pa (A) held for two beats = four eighths
    assert {p.sargam for p in tr.pitch_classes} == {"S", "R", "G", "m", "P", "D", "N"}
    assert tr.raga_candidates[0]["name"] == "Bilawal"


def test_no_notes_is_a_friendly_error():
    from swarlipi.pitch import Segmentation

    with pytest.raises(NotationError):
        transcribe(Segmentation([], 0.0, 0.0))
