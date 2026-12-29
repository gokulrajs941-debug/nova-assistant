# Nova: a private voice assistant for Windows

Say "Nova", ask for something, and it gets done. Nova hears you, works out what you want, does it on the PC and answers out loud. The speech, face and AI models all run on your own computer.

**[Get it free on the Microsoft Store](https://apps.microsoft.com/detail/9MTJD3B2GNLZ)** (listed as Nova AI Assistant)

![Nova answering a weather question and a follow-up](docs/screenshots/conversation.jpg)

I built this to learn how a voice assistant works from end to end: collecting the data, training models, testing them on my own voice, building the app around them, and getting it published.

## What it can do

- **Wakes up on its name.** A small CNN I trained listens for "Nova", and Whisper double-checks before anything happens.
- **Runs 869 tasks.** 50 core tasks go through a trained intent model. Another 819 are plugins: files, settings, media, maths, Office and VS Code shortcuts, PC health and more. The full list is in [TASKS.md](TASKS.md).
- **Follows a conversation.** Ask "what's the weather in London", then just "and tomorrow?".
- **Unlocks with your face.** It asks for a blink or a head turn, so holding up a photo isn't enough. There's a PIN as backup.
- **Answers open questions** with a local language model, if the PC has an NVIDIA card.
- **Learns from corrections.** Say "no, I meant..." and Nova saves the fix. After retraining, it goes back to the old model if the new one is clearly worse.
- **Asks before risky things.** Shutting down needs a yes, and messages are only drafted, never sent.

| Thinking | Listening, with the task list open |
|---|---|
| ![Nova thinking](docs/screenshots/thinking.jpg) | ![Nova listening](docs/screenshots/tasks.jpg) |

## How it works

```mermaid
flowchart TD
    mic([Mic]) --> wake[Wake word CNN]
    wake --> check[Whisper check]
    check --> vad[Silero VAD]
    vad --> stt[Whisper speech to text]
    stt --> intent[Intent + slots]
    intent -->|core task| act[Do it on the PC]
    intent -->|no match| finder[Plugin finder]
    finder -->|match| act
    finder -->|still no match| brain[Local LLM]
    brain --> act
    act --> voice([Spoken reply])
    brain --> voice
    cam([Camera]) --> face[Face match + liveness]
    face -->|unlock| act
```

## Which models are mine

| Part | Model | Where it comes from |
|---|---|---|
| Wake word | CNN, 60,817 parameters | **Trained from scratch by me** on my recordings, Google Speech Commands and LibriSpeech |
| Intent (50 tasks) | DistilBERT | **Fine-tuned by me** on 10,200 sentences I generated from templates |
| Slots ("5 minutes", "Spotify") | DistilBERT | **Fine-tuned by me** as a word tagger |
| Speech to text | Whisper | Ready-made (OpenAI) |
| Voice detection | Silero VAD | Ready-made |
| Face match | SFace | Ready-made (OpenCV Zoo) |
| Blink and head turn | MediaPipe landmarks | Ready-made landmarks, my own liveness check on top |
| Open questions | IBM Granite 4.1 3B, 4-bit | Ready-made |
| Voice | Piper | Ready-made |

## Results

These are small test sets, mostly my own voice and face, so read them as "works for me" and not as a benchmark.

| Part | Result | Tested on |
|---|---|---|
| Wake word CNN | 29 of 32 caught, 2 false alarms | 32 "Nova" clips and 735 other clips |
| Whisper small.en | 2.0% word error rate, 0.42 s on the GPU | 10 of my recorded commands |
| Intent | 86.8% correct | 114 sentences written by hand, worded differently from the training data |
| Slots | 18 of 22 fully correct | sentences written by hand |
| Face match | 97.8% of my photos accepted, 0 of 811 strangers | a webcam session kept out of the reference photos, plus public LFW faces |

On its own generated test set the intent model scores 99.9%. That number looks great and means very little, because those sentences come from the same templates as the training data. The 86.8% is the honest one.

## Things that didn't work

- **My own face model.** I trained a Siamese network with triplet loss and it collapsed: it accepted only 25.9% of my photos. I kept the notebook and moved to a pretrained model.
- **The wake word by itself.** It went off 6 times in one test while I was just talking. Adding my own speech as negative examples helped, and the Whisper check brought it down to 0 in the next live test.
- **The first face model I shipped with.** FaceNet scored 100% on my photos, but its weights are for research only. I swapped it for SFace, which scored a little lower but can be used in a Store app.
- **Fitting everything on a 6 GB graphics card.** Whisper medium and the language model don't fit together, so Nova picks a smaller Whisper when the language model is on.

## Skills and tools

- **Deep learning:** PyTorch, Keras, Hugging Face Transformers, CNNs, fine-tuning, 4-bit quantisation
- **Audio and vision:** log-mel features, Whisper, voice activity detection, OpenCV, MediaPipe
- **App:** Python 3.15, threading, Windows automation, PyWebView, JavaScript, three.js and GLSL shaders
- **Shipping:** PyInstaller, Inno Setup, MSIX, Microsoft Store submission, licence checks, a privacy policy

## Where to look in the code

| Folder | What's inside |
|---|---|
| [notebooks](notebooks) | The build, step by step, with notes on what I tried |
| [assistant/wake_word](assistant/wake_word), [asr](assistant/asr), [nlu](assistant/nlu), [face](assistant/face) | The models in use |
| [assistant/core/app.py](assistant/core/app.py) | The main loop that joins it all together |
| [assistant/plugins](assistant/plugins) | The plugin tasks. A new one is a single function with a few example sentences |
| [assistant/ui](assistant/ui) | The hologram screen |
| [tools/check_tasks.py](tools/check_tasks.py) | Checks that plugin tasks are unique, can be found, and run |

Good places to start: [training the wake word](notebooks/03_wake_word_cnn.ipynb), [the intent model](notebooks/06_intent_model.ipynb) and [liveness](notebooks/11_liveness.ipynb).

## Running it

The easy way is the [Store version](https://apps.microsoft.com/detail/9MTJD3B2GNLZ). It's a big download because the models come with it.

This repo has the code but not the trained models or my recordings and face photos, so it won't run straight after cloning. You would need to go through the notebooks in order and train on your own data. After that:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py            # the hologram window
python main.py --type     # type commands instead of talking
```

I built and tested it on Windows 11 with an RTX 4050 (6 GB). It works without an NVIDIA card too, but slower and without the language model. A few packages need extra install steps, which are written in [requirements.txt](requirements.txt).

## Privacy

Voice, face data and PIN stay on the PC. Nova only goes online for things that need it, like weather, news and web searches. The full text is in the [privacy policy](store/privacy_policy.txt).

## Licence

My code is not open source: all rights reserved, see [LICENSE](LICENSE). You're welcome to read it, but please don't copy, reuse or sell it. Third-party models and libraries keep their own licences, listed in [build/license.txt](build/license.txt).
