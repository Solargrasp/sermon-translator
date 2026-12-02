Live Korean → English sermon captions for your laptop, projector and congregants' phones.

## Download

| Your computer | File |
|---|---|
| **Windows** (most PCs) | `SermonTranslator-Setup.exe` |
| **Windows with an NVIDIA graphics card** (faster speech recognition) | `SermonTranslator-NVIDIA-Setup.exe` |
| **Mac with Apple Silicon** (M1 or newer) | `SermonTranslator-mac.dmg` |

Not sure which Windows file? Choose the first one. It works on every PC, and if it finds an NVIDIA card it will tell you the NVIDIA edition would be faster. Installing one edition over the other is fine.

## New in this version

- **한국어 화면:** press **한국어** at the top to show every button, setting, message and pop-up in Korean (press **English** to switch back). It starts in Korean automatically on a computer set to Korean. Captions on the projector and phones are unchanged.
- **Clear text:** a new **Clear text** button wipes the captions from this screen, the projector and phones (and phones that connect later won't see the old text). Pausing and starting again no longer clears anything by itself, so you choose when.
- **Glossary can hold thousands of terms:** only the terms that actually appear in what's being said (and the sentences just before) are sent with each line, so a big glossary costs nothing extra and doesn't slow translation down. A ready-made list of 122 church terms (가나안, 권사님, 구역 예배…) is ready to import: [church-terms.csv](https://github.com/Solargrasp/sermon-translator/raw/main/glossaries/church-terms.csv) (Glossary → Open glossary editor → Import CSV).

Earlier in 0.2.x: manual voice threshold, problem banners and test buttons, no stuck white window, speech recognition on AMD/Intel graphics cards, ElevenLabs for Full Cloud, fewer phantom captions, less lag, no downloads without asking, portable mode and a new icon.

## First-time setup

1. **Windows:** if a blue "Windows protected your PC" box appears, click **More info → Run anyway**.
   **Mac:** open the .dmg, drag the app to Applications, then right-click it → **Open** → **Open** the first time.
2. Allow microphone access, and allow the app on **private networks** so phones can connect.
3. Hybrid mode (recommended) needs an Anthropic API key: open the **API keys** tab and paste it. Full Local mode needs [Ollama](https://ollama.com) instead.
4. The first **Start** downloads the speech model (about 1.5 GB). Do this once before Sunday.
