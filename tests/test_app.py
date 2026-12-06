import pytest
from fastapi.testclient import TestClient

import app as web
from swarlipi.pitch import pitch_track, synthesize


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("SWARLIPI_DEMO_MODE", "1")
    return TestClient(web.app)


def test_index_and_config(client):
    assert "Swarlipi" in client.get("/").text
    cfg = client.get("/api/config").json()
    assert cfg["demo"] is True and len(cfg["samples"]) == 4


def test_transcribe_frames_from_browser(client):
    frames = pitch_track(synthesize([(62, 0.4), (64, 0.4), (66, 0.4), (69, 0.4), (62, 0.8)]), 22050)
    res = client.post("/api/transcribe", json={"frames": frames, "sa": "D"})
    assert res.status_code == 200
    assert res.json()["sargam_lines"][0].split()[:4] == ["S", "R", "G", "P"]


def test_transcribe_typed_sargam(client):
    res = client.post("/api/transcribe", json={"sargam": "S r g m P", "sa": "E"})
    assert res.json()["western_line"] == "E4 F4 G4 A4 B4"


def test_bad_input(client):
    assert client.post("/api/transcribe", json={"sargam": "S Q"}).status_code == 400
    assert client.post("/api/transcribe", json={}).status_code == 400
    assert client.post("/api/transcribe", json={"sample_id": "nope"}).status_code == 400
    silent = [[i * 0.02, None] for i in range(50)]
    res = client.post("/api/transcribe", json={"frames": silent})
    assert res.status_code == 400 and "No notes" in res.json()["detail"]


def test_demo_explain_sample(client):
    res = client.post("/api/explain", json={"sample_id": "bhupali_phrase"}).json()
    assert res["demo"] and res["explanation"]["likely_ragas"][0]["name"] == "Bhupali"
    assert all(c["ok"] for c in res["checks"])


def test_demo_explain_needs_key_for_own_singing(client):
    res = client.post("/api/explain", json={"sargam": "S R G"})
    assert res.status_code == 400 and "API key" in res.json()["detail"]


def test_live_explain_uses_explainer(monkeypatch):
    from swarlipi.samples import example_explanation

    monkeypatch.setenv("SWARLIPI_DEMO_MODE", "0")
    monkeypatch.setattr(web.explainer, "explain", lambda tr, lang: example_explanation("twinkle"))
    res = TestClient(web.app).post("/api/explain", json={"sargam": "S S P P D D P -", "sa": "C", "lang": "hi"})
    assert res.status_code == 200 and res.json()["language"] == "hi"
