Live Korean → English sermon captions for your laptop, projector and congregants' phones.

## Download

| Your computer | File |
|---|---|
| **Windows** (most PCs) | `SermonTranslator-Setup.exe` |
| **Windows with an NVIDIA graphics card** (faster speech recognition) | `SermonTranslator-NVIDIA-Setup.exe` |
| **Mac with Apple Silicon** (M1 or newer) | `SermonTranslator-mac.dmg` |

Not sure which Windows file? Choose the first one. It works on every PC, and if it finds an NVIDIA card it will tell you the NVIDIA edition would be faster. Installing one edition over the other is fine.

## New in this version

- **AMD and Intel graphics cards:** on Windows, speech recognition now runs on your graphics card (AMD Radeon, Intel Arc or NVIDIA) through whisper.cpp + Vulkan, instead of the processor. Automatic; see **Settings → Run speech recognition on**. Performance shows which engine and card are used. (Offline translation through Ollama also tries the graphics card.)
- **ElevenLabs for Full Cloud:** choose ElevenLabs Scribe (about US$0.22 per hour of audio) or OpenAI (about US$0.36 per hour) for speech recognition in Full Cloud mode. The **API keys** tab now says what each key is for, which are required for your mode, and what's still missing.
- **Fewer phantom captions:** a new background-noise filter stops room noise, hum and murmur from being "heard" as words (the stray "Thank you" / 감사합니다 lines). On Windows, Whisper's own silence filter adds a second check.
- **Less lag on slower computers:** faster speech recognition on PCs without an NVIDIA card, automatic catch-up when it falls behind, and a **Recognition speed** reading under Performance with a clear warning (and what to change) if the computer can't keep up.
- **Nothing downloads without asking:** if Ollama (offline translation) or the speech model is missing, Start shows a popup: choose Ollama's location, download it (with progress), or continue with cloud translation only.
- **New icon** for the app, installer and download page.
- **Portable mode:** install onto a USB drive and run it on any computer, with everything on the drive: settings, glossary, API key, transcripts, the speech model and offline translation (Ollama). On Windows, tick **Portable (USB drive)** in the installer; on Mac, copy the app to the drive and use **Settings → Portable mode**. Then **Prepare this drive for offline use** downloads the rest. Use a 32 GB+ drive formatted as exFAT.

## First-time setup

1. **Windows:** if a blue "Windows protected your PC" box appears, click **More info → Run anyway**.
   **Mac:** open the .dmg, drag the app to Applications, then right-click it → **Open** → **Open** the first time.
2. Allow microphone access, and allow the app on **private networks** so phones can connect.
3. Hybrid mode (recommended) needs an Anthropic API key: open the **API keys** tab and paste it. Full Local mode needs [Ollama](https://ollama.com) instead.
4. The first **Start** downloads the speech model (about 1.5 GB). Do this once before Sunday.
