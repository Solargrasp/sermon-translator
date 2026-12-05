Live Korean → English sermon captions for your laptop, projector and congregants' phones.

## Download

| Your computer | File |
|---|---|
| **Windows** (most PCs) | `SermonTranslator-Setup.exe` |
| **Windows with an NVIDIA graphics card** (faster speech recognition) | `SermonTranslator-NVIDIA-Setup.exe` |
| **Mac with Apple Silicon** (M1 or newer) | `SermonTranslator-mac.dmg` |

Not sure which Windows file? Choose the first one. It works on every PC, and if it finds an NVIDIA card it will tell you the NVIDIA edition would be faster. Installing one edition over the other is fine.

## New in this version

- **Start tells you what's missing:** pressing Start without the API key your mode needs (or when anything else stops it from starting) now shows a red message above the captions explaining why, with a button that opens the right tab. Before, nothing happened.
- **No more giant sentences after a long pause:** when the computer couldn't keep up with speech recognition, waiting speech was combined into one caption of up to 15 seconds (40+ words). That's now limited to 8 seconds. When the computer is too slow, a **Falling behind** message appears above the captions with what to change, and disappears once it keeps up again.
- **Audience screen fills the screen:** the 1–4 line limit is gone. The projector shows as many recent lines as fit, with older ones fading out at the top. Choose the **Text size** (now up to XXL) and **Line spacing** (Tight, Normal, Wide).
- **Big glossaries work better:** short names like 함 (Ham), 셋 (Seth) and 에서 (Esau) no longer get picked up inside everyday words such as 함께, 셋째 or 집에서. They only count as a whole word, or with a particle (함과, 롯의).
- **Glossary follows the meaning:** when a word can be a name or an everyday word (셋 = Seth or "three", 아이 = Ai or "child", 단 = Dan or "only"), the translator follows the sentence and uses your glossary rendering only when the name is meant. Terms marked **Exact** are still always replaced.
- **Close the glossary easily:** click anywhere outside it, or the new **✕** in its corner (Esc still works). If you have unsaved changes, it asks first.

Earlier in 0.2.x: 한국어 interface, Clear text button, glossaries with thousands of terms, manual voice threshold, problem banners and test buttons, no stuck white window, speech recognition on AMD/Intel graphics cards, ElevenLabs for Full Cloud, fewer phantom captions, less lag, no downloads without asking, portable mode and a new icon.

## First-time setup

1. **Windows:** if a blue "Windows protected your PC" box appears, click **More info → Run anyway**.
   **Mac:** open the .dmg, drag the app to Applications, then right-click it → **Open** → **Open** the first time.
2. Allow microphone access, and allow the app on **private networks** so phones can connect.
3. Hybrid mode (recommended) needs an Anthropic API key: open the **API keys** tab and paste it. Full Local mode needs [Ollama](https://ollama.com) instead.
4. The first **Start** downloads the speech model (about 1.5 GB). Do this once before Sunday.
