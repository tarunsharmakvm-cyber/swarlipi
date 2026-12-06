from types import SimpleNamespace

import pytest

from swarlipi import explainer
from swarlipi.explainer import ExplainerError
from swarlipi.samples import SAMPLES, example_explanation, sample_transcription


class FakeStream:
    def __init__(self, message):
        self.message = message

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return self.message


class FakeClient:
    """Records the request and returns a canned message, so tests need no API key."""

    def __init__(self, message):
        self.calls = []
        outer = self

        class Messages:
            def stream(self, **kwargs):
                outer.calls.append(kwargs)
                return FakeStream(message)

        self.beta = SimpleNamespace(messages=Messages())


def message(parsed=None, stop_reason="end_turn"):
    return SimpleNamespace(parsed_output=parsed, content=[], stop_reason=stop_reason, stop_details=None)


@pytest.mark.parametrize("sample_id", SAMPLES)
def test_example_explanations_pass_the_swara_check(sample_id):
    tr = sample_transcription(sample_id)
    checks = explainer.verify_swaras(example_explanation(sample_id), tr)
    assert checks and all(c.ok for c in checks)


def test_invented_swara_is_caught():
    tr = sample_transcription("bhupali_phrase")
    expl = example_explanation("bhupali_phrase")
    expl.likely_ragas[0].swaras_heard.append("M")  # tivra Ma was never sung
    checks = explainer.verify_swaras(expl, tr)
    assert checks[0].ok is False and checks[0].unheard_claims == ["M"]


def test_swara_names_are_normalised():
    assert explainer._letters(["Sa (S)", "komal Re (r)", "M'", "P"]) == ["S", "r", "M", "P"]


def test_explain_request_shape():
    tr = sample_transcription("yaman_phrase")
    fake = FakeClient(message(example_explanation("yaman_phrase")))
    out = explainer.explain(tr, "hi", client=fake)
    assert out.likely_ragas[0].name == "Yaman"
    call = fake.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["thinking"] == {"type": "adaptive"}
    assert call["fallbacks"] == "default"
    assert "temperature" not in call
    text = " ".join(b["text"] for b in call["messages"][0]["content"])
    assert "N. R G - R S" in text and "Yaman" in text and "Hindi" in text


def test_refusal_and_unreadable_answer():
    tr = sample_transcription("twinkle")
    with pytest.raises(ExplainerError):
        explainer.explain(tr, client=FakeClient(message(stop_reason="refusal")))
    with pytest.raises(ExplainerError):
        explainer.explain(tr, client=FakeClient(message(None)))


def test_markdown_rendering():
    tr = sample_transcription("bhairavi_phrase")
    expl = example_explanation("bhairavi_phrase")
    md = explainer.explanation_to_markdown(expl, tr, explainer.verify_swaras(expl, tr))
    assert "Bhairavi" in md and "✓ notes checked" in md and "X:1" in md
    assert "Bhairavi" in explainer.transcription_to_markdown(tr)
