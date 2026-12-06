import asyncio

import pytest

import mcp_server
from swarlipi.pitch import synthesize, write_wav


def test_tools_registered():
    names = {t.name for t in asyncio.run(mcp_server.server.list_tools())}
    assert {"transcribe_audio", "explain_melody", "raga_info"} <= names


def test_transcribe_wav(tmp_path):
    path = tmp_path / "hum.wav"
    write_wav(path, synthesize([(60, 0.4), (64, 0.4), (67, 0.4), (72, 0.4), (67, 0.4), (60, 0.8)]), 22050)
    md = mcp_server.transcribe_audio(path=str(path), sa="C")
    assert "S G P S' P S" in md and "```abc" in md


def test_transcribe_typed_and_errors():
    assert "Bhairavi" in mcp_server.transcribe_audio(sargam="S r g m P d n S'", sa="E")
    with pytest.raises(Exception):
        mcp_server.transcribe_audio(path="/no/such/file.wav")
    with pytest.raises(Exception):
        mcp_server.transcribe_audio()


def test_raga_info():
    assert "Mohanam" in mcp_server.raga_info("Bhupali")
    assert "not in the catalogue" in mcp_server.raga_info("Xyz")
