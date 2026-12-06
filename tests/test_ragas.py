import pytest

from swarlipi.ragas import RAGAS, SYMBOLS, find_raga, match_ragas, match_western, steps
from swarlipi.samples import sample_transcription


@pytest.mark.parametrize(
    "sample_id, raga, scale",
    [
        ("yaman_phrase", "Yaman", "Lydian"),
        ("bhupali_phrase", "Bhupali", "Major pentatonic"),
        ("bhairavi_phrase", "Bhairavi", "Phrygian"),
        ("twinkle", "Bilawal", "Major (Ionian)"),
    ],
)
def test_samples_match_expected_raga(sample_id, raga, scale):
    tr = sample_transcription(sample_id)
    assert tr.raga_candidates[0]["name"] == raga
    assert tr.western_candidates[0]["name"] == scale


def test_malkauns_needs_no_re_or_pa():
    weights = {s: 1.0 for s in steps("S g m d n")}
    assert match_ragas(weights)[0]["name"] == "Malkauns"


def test_catalogue_is_consistent():
    for r in RAGAS:
        assert 0 in r.swaras, r.name
        for phrase in (r.aroha, r.avaroha):
            letters = {tok.rstrip(".'") for tok in phrase.split()}
            assert letters <= {SYMBOLS[s] for s in r.swaras}, (r.name, phrase)


def test_find_raga_by_carnatic_name():
    assert find_raga("mohanam").name == "Bhupali"
    assert find_raga("nonexistent") is None


def test_western_scores():
    weights = {s: 1.0 for s in steps("S R g m P d n")}
    assert match_western(weights)[0]["name"] == "Natural minor (Aeolian)"
