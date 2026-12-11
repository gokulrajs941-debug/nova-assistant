"""Nova's voice.

Main voice: Microsoft's neural voices through edge-tts (free, no key, ~0.6 s, sounds human).
It needs internet and sends the reply text to Microsoft to be spoken.
No internet -> falls back to Windows' own voice (Zira / David), ~1 s.

    speaker = Speaker()
    speaker.say("Volume set to 40 percent.")       # blocks until done
    speaker.say("Hello", wait=False); speaker.stop()  # for interrupting later

Tamil words in a reply (from translate) are spoken with a Tamil voice, the rest in English.
Short replies that come up a lot ("Okay.", "Noted.") are cached on disk, so they're instant.
"""
import io
import re
import asyncio
import hashlib
import tempfile
import threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import sounddevice as sd
import soundfile as sf

from .. import config
from ..actions.winutil import powershell

_loop = None


def background_loop():
    global _loop
    if _loop is None:
        _loop = asyncio.new_event_loop()
        threading.Thread(target=_loop.run_forever, daemon=True).start()
    return _loop


from assistant.paths import CACHE as _CACHE
CACHE = _CACHE / "tts"
CACHE.mkdir(parents=True, exist_ok=True)

NEURAL_WAIT = 4.0     # seconds

TAMIL = re.compile(r"[஀-௿][஀-௿\s,.!?]*")


def trim(audio, sr, th=0.01, keep=0.05):
    """cut the silence the mp3 has at both ends ("Okay." came back as 2 s of audio)"""
    loud = np.flatnonzero(np.abs(audio) > th)
    if len(loud) == 0:
        return audio
    pad = int(keep * sr)
    return audio[max(0, loud[0] - pad): loud[-1] + pad]


def sentences(text):
    """split a long reply so the first sentence can play while the rest is still downloading"""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9஀-௿])", text.strip())
    return [p for p in parts if p.strip()]


def split_scripts(text):
    """'In Tamil, hello is: வணக்கம்' -> [('In Tamil, hello is:', 'en'), ('வணக்கம்', 'ta')]"""
    parts, pos = [], 0
    for m in TAMIL.finditer(text):
        if text[pos:m.start()].strip():
            parts.append((text[pos:m.start()].strip(), "en"))
        parts.append((m.group().strip(), "ta"))
        pos = m.end()
    if text[pos:].strip():
        parts.append((text[pos:].strip(), "en"))
    return parts


class Speaker:
    def __init__(self, voice=None, rate=None, offline=False):
        self.voice = voice or config.VOICE
        self.rate = rate or config.VOICE_RATE
        self.offline = offline            # True = always use the Windows voice
        self.last_engine = None
        self.speaking = False
        self._stop = False

    # ---------------------------------------------------------- making audio

    def _neural(self, text, voice):
        import edge_tts

        async def fetch():
            out = b""
            async for chunk in edge_tts.Communicate(text, voice, rate=self.rate).stream():
                if chunk["type"] == "audio":
                    out += chunk["data"]
            return out

        # one background event loop for all downloads (works inside Jupyter too, which already
        # has its own loop running so asyncio.run isn't allowed there)
        # the free service is usually ~1 s but sometimes 5+; after NEURAL_WAIT give up and use the
        # Windows voice for that sentence, so Nova never sits there silent
        fut = asyncio.run_coroutine_threadsafe(fetch(), background_loop())
        try:
            mp3 = fut.result(timeout=NEURAL_WAIT)
        except Exception:
            fut.cancel()
            raise

        return sf.read(io.BytesIO(mp3), dtype="float32")

    def _windows(self, text):
        """Windows' own voice through PowerShell System.Speech - slower to start (~1 s) but safe to
        call from any thread, unlike pyttsx3"""
        path = Path(tempfile.gettempdir()) / f"nova_tts_{threading.get_ident()}.wav"
        text = text.replace("'", "''")
        powershell(
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"try {{ $s.SelectVoice((($s.GetInstalledVoices() | % {{ $_.VoiceInfo.Name }}) -match '{config.OFFLINE_VOICE}')[0]) }} catch {{}}; "
            "$s.Rate = 1; "
            f"$s.SetOutputToWaveFile('{path}'); $s.Speak('{text}'); $s.Dispose()")
        return sf.read(path, dtype="float32")

    def synth(self, text):
        """text -> (audio, sample_rate). Tries neural, falls back to Windows."""
        parts = split_scripts(text) or [(text, "en")]
        clips, sr_out = [], 24000
        for chunk, lang in parts:
            voice = config.TAMIL_VOICE if lang == "ta" else self.voice
            key = hashlib.md5(f"{voice}|{self.rate}|{chunk}".encode()).hexdigest()
            cached = CACHE / f"{key}.wav"
            if cached.exists():
                audio, sr = sf.read(cached, dtype="float32")
                self.last_engine = "cache"
            else:
                audio = None
                if not self.offline:
                    try:
                        audio, sr = self._neural(chunk, voice)
                        self.last_engine = "neural"
                        if len(chunk) <= 40:          # keep the short common ones
                            sf.write(cached, audio, sr)
                    except Exception:
                        audio = None
                if audio is None:
                    if lang == "ta":
                        continue                       # Windows has no Tamil voice, skip that bit
                    audio, sr = self._windows(chunk)
                    self.last_engine = "windows"
            if audio.ndim > 1:
                audio = audio.mean(axis=1)
            audio = trim(audio, sr)
            if sr != sr_out:                           # simple resample so the parts join up
                idx = np.linspace(0, len(audio) - 1, int(len(audio) * sr_out / sr))
                audio = np.interp(idx, np.arange(len(audio)), audio).astype("float32")
            clips += [audio, np.zeros(int(0.12 * sr_out), "float32")]
        return (np.concatenate(clips) if clips else np.zeros(1, "float32")), sr_out

    # ---------------------------------------------------------- playing

    def say(self, text, wait=True):
        """speak sentence by sentence: all sentences download at the same time,
        the first one starts playing as soon as it's ready"""
        if not text:
            return
        self._stop = False
        self.speaking = True
        pool = ThreadPoolExecutor(max_workers=3)
        clips = pool.map(self.synth, sentences(text))      # results come back in order
        player = threading.Thread(target=self._play_all, args=(clips, pool), daemon=True)
        player.start()
        if wait:
            player.join()

    def _play_all(self, clips, pool):
        try:
            for audio, sr in clips:
                if self._stop:
                    break
                sd.play(audio, sr)
                sd.wait()
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
            self.speaking = False

    def stop(self):
        self._stop = True
        sd.stop()
        self.speaking = False
