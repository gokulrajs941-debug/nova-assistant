# Nova - a voice assistant for Windows

Nova is a personal voice assistant I built for my own Windows PC. It works like Siri or Alexa, but it runs on my machine, and most of the models are ones I trained myself.

You say "Nova", then a command: "set a timer for 5 minutes", "turn the volume up", "who am I?". Nova does it and answers out loud. A 3D hologram orb in the window reacts while it listens and talks.

![progress](reports/charts/1_progress.png)

## What it does

- **Wake word:** my own small CNN listens for "Nova", and Whisper double-checks it so normal talking doesn't wake it up.
- **Speech to text:** Whisper (medium.en / small.en / base.en, chosen by free GPU memory).
- **Understanding:** a DistilBERT intent classifier (50 tasks) plus a DistilBERT slot tagger ("5 minutes", "spotify", "mum").
- **50 PC tasks:** apps, volume, brightness, screenshots, timers, reminders, notes, web search, weather, music, email and WhatsApp drafts, lock, and more.
- **Face recognition with liveness:** FaceNet embeddings and a MediaPipe blink / head-turn check, so a photo doesn't unlock it.
- **AI brain:** IBM Granite 4.1 3B in 4-bit, running locally on the GPU. It handles chat and turns vague requests into commands ("the screen is so dark" -> brightness up). It loads only when needed and unloads when idle.
- **Learns from me:** when I say "no, I meant ...", Nova saves the fix, and the intent model retrains itself once a week, but only keeps the new model if it scores at least as well.
- **Hologram UI:** three.js inside a PyWebView window.
- **Windows installer:** a PyInstaller build packaged with Inno Setup.

Everything runs offline except the voice (edge-tts) and the web tasks. Face templates, voice recordings and logs never leave the PC.

## How well it works

| Part | Model | Result |
|---|---|---|
| Wake word | own CNN (61k params) + Whisper check | 29/32 "Nova" caught on the test set, 0 false wake-ups while talking in the live test |
| Speech to text | Whisper small.en | 2.0% WER on my commands |
| Intent | DistilBERT (67M) | 86.8% on real sentences I actually said |
| Face | FaceNet (23.5M) | 135/135 of my photos, 0/811 strangers let in |
| Brain | Granite 4.1 3B, 4-bit | about 1 s per answer, 2.2 GB of GPU memory |

The charts in [reports/charts](reports/charts) come from [notebooks/15_model_report.ipynb](notebooks/15_model_report.ipynb).

## How it's built

```
mic -> wake word CNN -> Whisper check -> Silero VAD -> Whisper -> intent + slots -> action -> voice
                                                                  \-> (unknown) -> local LLM brain
camera -> MediaPipe -> FaceNet + liveness   (who am I / face lock)
```

I built it step by step in Jupyter notebooks (`notebooks/01` to `16`). Each one has notes on what I tried and what didn't work. The finished code lives in the `assistant/` package, and `main.py` runs it.

## Running it

Built and tested on Python 3.15 and Windows 11, with an RTX 4050 (6 GB). It also runs on the CPU, just slower.

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py            # hologram window
python main.py --type     # type commands instead of talking
python main.py --selftest
```

The trained models, datasets and my face and voice data aren't in this repo. They're either too big or personal. To get the models, run the notebooks in order, or download them from Hugging Face (link coming).

## Licences

My code is not open source: all rights reserved, see [LICENSE](LICENSE). You can read it, but please do not copy, reuse or sell it. Third-party models and libraries keep their own licences (see [build/license.txt](build/license.txt)). One thing to note: the FaceNet VGGFace2 weights are for research only, so I'll swap them for a commercially licensed face model before selling anything.
