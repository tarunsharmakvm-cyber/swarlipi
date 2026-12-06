# Swarlipi: notes for Claude Code

- Python 3.10+. Install with `pip install -r requirements-dev.txt`; run tests with `pytest` (no API key or microphone needed: tests synthesise audio and use a fake Claude client).
- Run the app with `uvicorn app:app --reload`; `SWARLIPI_DEMO_MODE=1` gives example explanations for the built-in samples without API calls.
- Pitch detection exists twice on purpose: `static/pitch.js` (browser, so audio never leaves the device) and `swarlipi/pitch.py` (CLI, MCP, tests). Keep the YIN parameters (FMIN, FMAX, threshold, frame and hop sizes) the same in both. Notes are always segmented in Python (`segment_notes`).
- `swarlipi/schema.py` is the contract with Claude and the front end. If you change `MusicExplanation`, update `static/app.js`, `explanation_to_markdown` and `samples/explanations/*.json`.
- Every swara Claude lists in `swaras_heard` must appear in the detected notes; `verify_swaras` checks this. Keep that guarantee.
- Default model is `claude-opus-5-5` (override with `SWARLIPI_MODEL`). Don't add `temperature` or thinking budgets: the model rejects them.
- Be honest about accuracy in the UI and README. Raga guesses are "sounds like", never certain.
- `static/vendor/abcjs-basic-min.js` is abcjs 6.7.3 (MIT, see abcjs-LICENSE.md), vendored so the page works offline.
