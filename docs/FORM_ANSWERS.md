# Claude Student Builds: draft form answers

These are drafts. Rewrite them in your own words, especially "How did you build it?", because it should describe what you actually did. Before submitting, try it with your own voice and an API key.

**Title**
Swarlipi: hum a tune, get sargam, sheet music and the raga behind it

**Category**
Art and music (Education also fits)

**How did you build it?** (a few sentences)
Many of us learn songs by ear, but writing down what we sing, or knowing which raga a tune is in, usually needs a teacher. I built Swarlipi with Claude Code: you hum or sing into the browser and it writes the tune out in Indian sargam (with komal and tivra swaras) and in Western staff notation you can play back or download. Pitch detection runs in the browser with the YIN algorithm, so the recording never leaves the device, and it works out your Sa and your own tuning, so you don't have to sing at concert pitch. Then the Claude API explains which raga or Western scale the tune sounds like, the traditional mood and time, and gives practice tips and exercises in sargam, in English, Hindi or five other Indian languages. A check in code makes sure every swara Claude says you sang was really detected. I also made it an MCP server for Claude Desktop and Claude Code, and a Claude Skill for Claude.ai. I chose the idea, decided how honest it should be about accuracy, and tested it with sample phrases in the style of Yaman, Bhupali and Bhairavi.

**Which Claude products did you use?**
Claude Code, Claude API, MCP, Skills

**Repo link**
https://github.com/tarunsharmakvm-cyber/swarlipi

**Photos or video (optional)**
Upload the four screenshots in `docs/screenshots/`. A 60 second screen recording is better: press Record, hum Sa Re Ga Pa Dha, stop, show the sargam and the staff, press Play back, then press Explain (with your API key running) and pick Hindi.
