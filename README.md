# 🎵 Swarlipi (स्वरलिपि)

Built by Tarun Sharma and Claude.

**Hum a tune. Get it written in Indian sargam and Western sheet music, and learn which raga or scale it sounds like.**

Lots of people in India learn music by ear: from a teacher, from film songs, from a bhajan at home. Writing down what you sing is hard if you don't already know notation, and finding out "which raga is this?" usually means asking someone who knows. Swarlipi lets you sing or hum into your phone or laptop and get:

- **Sargam** (S R G m P …) with komal and tivra swaras marked, in Roman letters and Devanagari
- **Western notation** drawn on a staff, with playback and an ABC file you can open in MuseScore and other notation apps
- **Sa detection**: it works out your home note, and your own tuning, so you don't need to sing at A440
- **A pitch check**: which swaras you sang sharp or flat, in cents
- **Closest ragas and scales** by the notes you used, with aroha, avaroha, thaat and Carnatic equivalents
- **A Claude explanation**: which raga it sounds like and why, the Western mode, the traditional mood and time, and practice tips and exercises built on what you sang, in English, Hindi, Hinglish, Bengali, Tamil, Telugu or Marathi
- **A swara check**: every swara Claude says you sang is checked against the notes that were really detected

You can also type sargam instead of singing. It also works as an **MCP server** (inside Claude Desktop or Claude Code), a **Claude Skill** (in Claude.ai) and a **command line tool**.

| Recording | Sargam and sheet music | Claude's explanation | From a recording |
|---|---|---|---|
| ![Recording](docs/screenshots/1-record.png) | ![Sheet music](docs/screenshots/2-sheet-music.png) | ![Explanation](docs/screenshots/3-explanation.png) | ![From a recording](docs/screenshots/4-from-recording.png) |

> **Accuracy, honestly:** automatic transcription makes mistakes, especially with fast ornaments, background noise and songs with music behind them. Raga guesses from a short phrase are a starting point for learning, not a verdict. See [Limitations](#limitations).

---

## Quick start

You need Python 3.10 or newer.

```bash
git clone https://github.com/tarunsharmakvm-cyber/swarlipi.git
cd swarlipi
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Try it without an API key (demo mode)

```bash
SWARLIPI_DEMO_MODE=1 uvicorn app:app        # Windows PowerShell: $env:SWARLIPI_DEMO_MODE=1; uvicorn app:app
```

Open http://localhost:8000. Recording, audio files and typed sargam all work fully in demo mode, because transcription runs without AI. **Try a sample** → **Write it out** → **Explain** shows pre-written example explanations for the four built-in samples. Explaining your own singing needs an API key.

Use Chrome, Edge, Firefox or Safari. The microphone needs `localhost` or HTTPS.

### Run it for real

Sign in to the Claude API with `ant auth login` (no key to copy), or create an API key at [platform.claude.com](https://platform.claude.com) and set it:

```bash
export ANTHROPIC_API_KEY=sk-ant-...   # Windows PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-..."
uvicorn app:app
```

### Tips for a clean transcription

- Hum or sing on "aa" or "la", one note at a time. Words with lots of consonants confuse the detector.
- Use a quiet room and no music in the background. One voice or one instrument (flute, harmonium melody, violin) at a time.
- If the sargam looks shifted, pick **Sa** yourself instead of **Detect**.

---

## Use it inside Claude (MCP server)

The MCP server gives Claude three tools:

- `transcribe_audio`: a WAV file or typed sargam → sargam, Western notes, ABC and closest ragas (runs locally, no API key)
- `explain_melody`: the full Claude explanation with practice tips and the swara check
- `raga_info`: aroha, avaroha, thaat, time and equivalents for a raga in the catalogue

**Claude Code**

```bash
claude mcp add swarlipi -- /full/path/to/swarlipi/.venv/bin/python /full/path/to/swarlipi/mcp_server.py
```

**Claude Desktop**: add this to `claude_desktop_config.json` (Settings → Developer → Edit Config):

```json
{
  "mcpServers": {
    "swarlipi": {
      "command": "/full/path/to/swarlipi/.venv/bin/python",
      "args": ["/full/path/to/swarlipi/mcp_server.py"],
      "env": { "ANTHROPIC_API_KEY": "sk-ant-..." }
    }
  }
}
```

Then ask: *"Transcribe ~/Music/hum.wav into sargam and tell me which raga it is close to."*

## Use it in Claude.ai (Skill)

The folder [`skills/raga-scale-explainer`](skills/raga-scale-explainer) is a Claude Skill. Zip that folder and upload it in Claude.ai under **Settings → Capabilities → Skills**. Then paste sargam (or the output of the app) into a chat and ask which raga it is: Claude follows the same method, notation and raga catalogue. No server needed.

## Command line

```bash
python -m swarlipi hum.wav                        # sargam, Western notes, closest ragas
python -m swarlipi hum.wav --sa C# --explain      # set Sa yourself and ask Claude
python -m swarlipi --sargam "S r g m P d n S'" --sa E --explain --lang hi
python -m swarlipi hum.wav --abc > hum.abc        # open in MuseScore or abcjs
```

The command line and MCP server read WAV files. Convert other formats with `ffmpeg -i song.m4a song.wav`. The web page reads any format your browser can play.

---

## How it works

```
 Microphone / audio file (in the browser)          WAV file (CLI, MCP)
            │                                              │
   YIN pitch detection (static/pitch.js)        YIN (swarlipi/pitch.py)
            │  pitch track only, audio stays on the device │
            └──────────────────────┬───────────────────────┘
                                   ▼
                 Notes: smoothing, own-tuning grid, segmentation
                                   │
                 Sa detection · sargam · Western · ABC · pitch check
                                   │
                 Raga and scale matcher (17 ragas, 10 Western scales)
                                   │
              ┌────────────────────┴───────────────────┐
              ▼                                        ▼
     Shown straight away                Claude API (claude-opus-5-5,
     (no AI needed)                     adaptive thinking, structured output)
                                                       │
                                  swara check: every swara Claude claims is in the notes
```

- **`static/pitch.js`** and **`swarlipi/pitch.py`**: the [YIN](http://audition.ens.fr/adc/pdf/2002_JASA_YIN.pdf) pitch detector, in JavaScript for the browser and in NumPy for files. Notes are segmented in Python with a median filter and hysteresis. Before rounding to notes, Swarlipi finds the singer's own tuning (a circular mean of how far every frame sits from the A440 grid), so a melody hummed 30 cents flat still gives clean notes.
- **`swarlipi/notation.py`**: Sa detection (which note makes the melody fit a raga best, with weight for long and final notes), sargam with octave marks, Western names, tempo estimate and ABC notation.
- **`swarlipi/ragas.py`**: a catalogue of 17 common ragas with thaat, aroha, avaroha, traditional time and Carnatic and Western equivalents, and a matcher that scores how well the sung notes fit each one.
- **`swarlipi/explainer.py`** and **`prompts.py`**: sends the notes (as text, never the audio) and the candidates to Claude, which returns a `MusicExplanation` (see `schema.py`) through structured outputs. The swara check then compares Claude's claims with the detected notes and shows **✓ Notes checked** or **⚠ Not in your notes** for each raga.
- **`app.py`** and **`static/`**: the FastAPI web app. Staff notation is drawn with [abcjs](https://www.abcjs.net/) (MIT, vendored in `static/vendor/`).
- **`mcp_server.py`**, **`skills/raga-scale-explainer/`** and **`swarlipi/__main__.py`**: the MCP server, the Claude Skill and the command line.

### Why the swara check matters

Claude is good at reasoning about ragas, but it should only describe what you actually sang. If it says the phrase uses tivra Ma and the detector never heard tivra Ma, you should know. The check is done in code, not by Claude.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests need no microphone and no API key. They synthesise melodies (including one with vibrato and background hiss, and one sung 35 cents off A440), run them through the full pitch → notes → sargam pipeline and check the notes, Sa and raga matches. A fake Claude client checks the API request and the swara check.

## Built with

- **Claude Code**: used to design, write and test the whole project, including the browser checks with a simulated microphone
- **Claude API**: structured outputs, adaptive thinking, streaming and server-side refusal fallback, with `claude-opus-5-5`
- **MCP**: the Model Context Protocol server in `mcp_server.py`
- **Agent Skills**: the `raga-scale-explainer` Skill

## Limitations

- **One melody at a time.** Chords, songs with backing music and two people singing together will not transcribe properly.
- **Ornaments are simplified.** Meend (glides), gamak and fast murkis are turned into steps or dropped. Very short notes (under about 70 ms) are ignored.
- **Repeated notes** need a small break between them ("la la"); a smooth "aaaa" on one note reads as one long note.
- **Sa detection is a guess.** Melodies that end away from Sa, or use only a few notes, can get the wrong Sa. You can always set it yourself.
- **Rhythm is approximate.** The beat is estimated from the most common note length, lengths are rounded to eighth notes, and there are no bar lines.
- **Raga identification from a short phrase is uncertain.** Many ragas share the same notes (Bhupali and Deshkar, for example) and differ in movement and emphasis. The note-set matcher ignores movement; Claude reasons about phrases but only sees the detected notes, not the sound.
- **Tested on synthesised audio.** The automated tests use generated tones with vibrato and noise. Accuracy on real voices varies with the microphone, the room and the singer.
- Swarlipi is a study aid. Learning with a teacher and a tanpura is still the best way to learn a raga.

## Privacy

Recording and pitch detection happen in your browser; audio is never uploaded. When you ask for an explanation, only the list of detected notes is sent to the Claude API.

## Licence

MIT. See [LICENSE](LICENSE). abcjs is MIT licensed, see `static/vendor/abcjs-LICENSE.md`.
