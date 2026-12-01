# Sermon Translator

Semi-live Korean → English translation of sermons, with captions in a desktop window, on congregants' phones, and on a projector or OBS stream. The target is 3–5 seconds behind the speaker.

![Laptop and projector screens (sample captions)](docs/screens/two-screens.png)

## Modes

| Mode | Speech recognition | Translation | Needs internet | Use when |
|---|---|---|---|---|
| **Hybrid** (default) | Whisper on this computer | Claude (cloud) | Yes, text only | Normal Sunday use. Best quality. |
| **Full Local** | Whisper on this computer | Local LLM via Ollama | No | No reliable internet, or no data may leave the building |
| **Full Cloud** | OpenAI `gpt-4o-transcribe` | Claude (cloud) | Yes, audio + text | The laptop is too weak for local Whisper |

In Hybrid and Full Cloud modes, if a cloud translation request fails (for example, the Wi-Fi drops), that line is automatically translated by Ollama when it is installed.

Japanese can be turned on under **Settings → Languages (experimental)**. The pipeline already translates into several languages at once, and the glossary has a Japanese column.

## How it works

```
mic / soundboard ─► VAD chunker ─► Whisper (Korean text) ─► translator (EN, JA…) ─► desktop / phones / OBS
                     cuts at pauses;  mlx-whisper on Apple     Claude or Ollama, with the
                     forces a cut by  Silicon, faster-whisper  last few chunks as context
                     ~4–7 s           (CUDA/CPU) elsewhere     and the church glossary
```

* **Chunking** (`segmenter.py`): A chunk ends at a natural pause. Once a chunk is longer than about 4 s, a shorter pause is enough to end it, and there is a hard cut at 7 s. This keeps captions flowing even though Korean puts the verb at the end of the sentence.
* **Whisper hallucination filter** (`filters.py`): Drops YouTube-style phantom phrases such as 시청해주셔서 감사합니다, repeated-word loops, and filler sounds.
* **Glossary** (`Glossary` tab → **Open glossary editor**): a table of Korean → English (→ Japanese) terms that steers Whisper's spelling and how terms are translated (목사님 → Pastor, 권사님 → Kwonsa, …). Add your church's name, the pastors' names and your ministries. Tick **Exact** on a row to force that exact output every time: the term is swapped for a placeholder before translation and replaced with your text afterwards, so the AI cannot reword it. The editor checks for missing or duplicate terms, has search, and an "Edit as text" mode (`Korean = English = Japanese`, `!` prefix for exact).
* **Glossary spreadsheets**: **Export CSV** saves the glossary for Excel, Numbers or Google Sheets (columns `Korean, English, Japanese, Exact`; put `yes` in Exact for exact rows). **Import CSV** reads it back, including files saved by Korean Excel (CP949), semicolon-separated files, and files with no header row. Before anything changes you see how many terms are new, which existing terms would change, and which rows were skipped and why; then choose **Add & update** or **Replace whole list**, review the highlighted rows, and Save.
* **Transcripts**: Each service is saved as Markdown in `Documents/SermonTranslator/`.

## Two screens: laptop + projector

Press **Windows + P → Extend** (Mac: System Settings → Displays → use as *Extended display*), then click **Audience screen** in the app. The projector shows clean, large captions; the laptop keeps all the controls.

| Laptop (operator) | Projector (congregation) |
|---|---|
| Live Korean + English, timing, settings | English captions only, newest line in white |
| Small live preview of the projector | Before the service: a big QR code for phones |
| **Blank** button (or press **B**): hides captions for prayer, announcements, music | Captions dim automatically after 20 s of silence |
| Lines on screen (1–4), text size (S–XL), show Korean, corner QR | Press **Esc** on it to close |

If only one screen is detected (or the screens are set to *Duplicate*), the audience screen opens as a normal window. Screenshots: [`docs/screens/`](docs/screens).

## Usage & costs

Every service records how many tokens and cloud-speech minutes it used. To see it, open **Settings → Usage & costs** while no service is running. It opens in your web browser and shows cost per service, cost per hour, and a breakdown by translation model, with a CSV export. Cost information never appears on the live screens or phones. Figures are estimates from list prices; your Anthropic Console bill is the final word.

![Usage page (sample data)](docs/screens/usage.png)

## Hardware guide (local Whisper)

| Computer | Expected |
|---|---|
| Apple Silicon M1 Pro / M2 or newer, 16 GB+ | ✅ `large-v3-turbo` comfortably real-time |
| Windows + NVIDIA RTX (6 GB+ VRAM) | ✅ very fast |
| Base M1 8 GB | ⚠ works; close other apps; Full Local mode (Whisper + LLM) is too much |
| CPU-only Windows laptop | ❌ use **Full Cloud**, or `medium` model with reduced accuracy |

Full Local mode also runs a 7B translation model, so it needs 16 GB+ RAM (more on Windows without a GPU).

## Running from source (development)

```bash
python3.11 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"            # add ,cuda on Windows with an NVIDIA GPU
python -m sermon_translator        # opens the desktop window
```

* Test without a live pastor: `python -m sermon_translator --simulate recorded_sermon.mp3`. This plays the file in real time through the full pipeline.
* `--no-window` opens the UI in your browser instead.
* Run the tests: `pytest`

First start downloads the Whisper model (~1.5 GB) into the user cache. Later starts take a few seconds.

### API keys
Enter them in the **API keys** tab. They are stored in macOS Keychain or Windows Credential Manager. The `ANTHROPIC_API_KEY` and `OPENAI_API_KEY` environment variables also work and take precedence.

* Anthropic key: needed for Hybrid and Full Cloud.
* OpenAI key: needed only for Full Cloud (speech-to-text).

### Full Local setup
Install [Ollama](https://ollama.com), then run:
```bash
ollama pull qwen2.5:7b
```
You can choose a different model in Settings. Use **Settings → Test Ollama** to check the speed and quality.

## Building the installable apps

| Platform | Command | Output |
|---|---|---|
| macOS (Apple Silicon) | `./packaging/build_mac.sh` | `dist/SermonTranslator-mac-arm64.dmg` |
| Windows | `.\packaging\build_windows.ps1` (`-NoCuda` for a smaller CPU-only build) | `dist/SermonTranslator-Setup.exe` (with Inno Setup) or `.zip` |

Each platform must be built on that platform. `.github/workflows/build.yml` builds both on GitHub Actions when you push a `v*` tag.

Distribution notes:
* **macOS**: Unsigned apps trigger a Gatekeeper warning (right-click → Open the first time). For smooth distribution, sign and notarize with an Apple Developer ID (set `CODESIGN_ID`). The app asks for microphone permission on first Start.
* **Windows**: SmartScreen may warn for unsigned installers. On first launch, allow the app through the firewall on **Private networks** so phones can connect.

## Sunday setup checklist

1. Connect the soundboard output (aux/record out) to the laptop, using a USB audio interface if needed. This gives much better accuracy than the room microphone.
2. Pick the input under **Live → Audio input** and confirm the level meter moves.
3. Put the laptop and phones on the same Wi-Fi. Show the QR code (Live tab) on a slide or print it.
4. Press **Start** a few minutes early so the models are loaded.
5. Watch **Behind speaker** in the Live tab. It should stay around 3–5 s.

## Roadmap ideas
* Detect Bible references and show verse text from a licensed English/Japanese Bible.
* Re-translate the previous line when a sentence completes, to improve fragment quality.
* Operator correction: edit a line live and push the fix to phones.
* Speaker-specific glossary profiles (guest preachers).
