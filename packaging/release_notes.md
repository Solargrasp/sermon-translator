Live Korean → English sermon captions for your laptop, projector and congregants' phones.

## Download

| Your computer | File |
|---|---|
| **Windows** (most PCs) | `SermonTranslator-Setup.exe` |
| **Windows with an NVIDIA graphics card** (faster speech recognition) | `SermonTranslator-NVIDIA-Setup.exe` |
| **Mac with Apple Silicon** (M1 or newer) | `SermonTranslator-mac.dmg` |

Not sure which Windows file? Choose the first one. It works on every PC, and if it finds an NVIDIA card it will tell you the NVIDIA edition would be faster. Installing one edition over the other is fine.

## New in this version

- **Tell it about today's sermon (optional):** Live tab → **This sermon**: type the Bible passage (e.g. 히브리서 10:19-25) and the topic or title. The translator uses it to recognise quotations from the passage, names and the theme, and speech recognition is primed with the passage when it's written in Korean. Can be changed during a service; never shown to the audience.
- **USB drive ejects after closing the app:** Ollama's translation runner kept running in the background after the app closed, holding files on the drive, so Windows said it was still in use. Every helper program now ends together with the app, even if the app crashes or is closed from Task Manager.
- **Caption length, live:** Live tab → **Caption length** has sliders for how much speech goes into each caption, the longest a caption may be, and how long a pause ends one. Changes apply right away, during a service.
- **No more lone 1–3 word captions:** a short piece that doesn't finish a sentence (e.g. “그래서 우리가”) now waits up to 2.5 seconds and is joined with what comes next. Adjustable with the “Join pieces shorter than…” slider.
- **Translator's notes stay off the projector:** if the translator adds a comment (e.g. “this word was probably misheard”), it's now shown in yellow under the line on your screen only, never on the projector or phones.
- **Remove a wrong line:** hover over a line on your screen and press **✕** to take it off the projector and phones. It also stops the translator from building on it.

Earlier in 0.2.x: clearer Start errors, shorter catch-up captions, audience screen without a line limit, easier glossary, 한국어 interface, Clear text button, glossaries with thousands of terms, manual voice threshold, problem banners and test buttons, no stuck white window, speech recognition on AMD/Intel graphics cards, ElevenLabs for Full Cloud, fewer phantom captions, less lag, no downloads without asking, portable mode and a new icon.

## First-time setup

1. **Windows:** if a blue "Windows protected your PC" box appears, click **More info → Run anyway**.
   **Mac:** open the .dmg, drag the app to Applications, then right-click it → **Open** → **Open** the first time.
2. Allow microphone access, and allow the app on **private networks** so phones can connect.
3. Hybrid mode (recommended) needs an Anthropic API key: open the **API keys** tab and paste it. Full Local mode needs [Ollama](https://ollama.com) instead.
4. The first **Start** downloads the speech model (about 1.5 GB). Do this once before Sunday.
