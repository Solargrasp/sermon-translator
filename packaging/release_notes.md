Live Korean → English sermon captions for your laptop, projector and congregants' phones.

## Download

| Your computer | File |
|---|---|
| **Windows** (most PCs) | `SermonTranslator-Setup.exe` |
| **Windows with an NVIDIA graphics card** (faster speech recognition) | `SermonTranslator-NVIDIA-Setup.exe` |
| **Mac with Apple Silicon** (M1 or newer) | `SermonTranslator-mac.dmg` |

Not sure which Windows file? Choose the first one. It works on every PC, and if it finds an NVIDIA card it will tell you the NVIDIA edition would be faster. Installing one edition over the other is fine.

## New in this version

- **Fixed: speech not being picked up (0.2.1).** The new noise filter was too strict for some microphones, especially wireless lapel mics with their own noise reduction, so nothing got recognised or translated. It's gentler now (still blocks hum and room murmur), and relaxes itself automatically if sound keeps coming in without any speech being detected.
- **Set the voice threshold yourself:** Live → Voice detection → **Manual**, then drag the slider so the yellow line on the level meter sits just above the bar when nobody speaks. Sound louder than the line counts as voice. Works during a service. **Automatic** (the default) learns the room by itself and shows its threshold on the same meter.
- **Problems are shown clearly:** if speech recognition or translation fails (e.g. a key without the right permission), a red banner above the captions says what's wrong and what to do, and stays until it works again.
- **Test buttons** in the API keys tab check your Claude, ElevenLabs or OpenAI key in seconds, without starting a service.
- **No more stuck white window:** closing the app now quits it completely (including the speech engine and Ollama helpers). If an old copy is still running in the background, a newly opened one closes it and takes over (never during a live service). A "Starting…" screen shows while it loads from a USB drive.
- **New icon shows everywhere:** Setup now tells Windows to refresh icons, so File Explorer no longer shows the old icon for the updated app. The app also carries its version (right-click → Properties → Details).
- **Updating a USB install is automatic:** the Windows installer now finds your portable (USB) install, suggests that folder and ticks **Portable** for you, so an update doesn't accidentally go onto the computer instead.
- **Finds Ollama you downloaded before:** an Ollama in the `SermonTranslator-data` folder next to the app (e.g. on your USB drive) is found automatically, even if portable mode got switched off by a reinstall.
- **Choosing Ollama's location keeps its models:** pointing at a copy the app downloaded (…\SermonTranslator-data\ollama\windows\ollama.exe) uses the translation model stored next to it, instead of asking to download 4.7 GB again.

Earlier in 0.2.x: speech recognition on AMD/Intel graphics cards, ElevenLabs for Full Cloud, fewer phantom captions, less lag, no downloads without asking, portable mode and a new icon.

## First-time setup

1. **Windows:** if a blue "Windows protected your PC" box appears, click **More info → Run anyway**.
   **Mac:** open the .dmg, drag the app to Applications, then right-click it → **Open** → **Open** the first time.
2. Allow microphone access, and allow the app on **private networks** so phones can connect.
3. Hybrid mode (recommended) needs an Anthropic API key: open the **API keys** tab and paste it. Full Local mode needs [Ollama](https://ollama.com) instead.
4. The first **Start** downloads the speech model (about 1.5 GB). Do this once before Sunday.
