"""Personal settings. Change these to your own."""

HOME_CITY = "London"          # weather when no city is said
HOME_CURRENCY = "GBP"         # "dollar to rupee" style questions fill in from here
NEWS_REGION = "GB"            # Google News edition: GB, IN, US...
TRANSLATE_FROM = "en"

# Nova's voice (08). Neural voices need internet; the offline one is Windows' own.
# "piper" = offline Cori voice (models/tts, free to sell - the Store version uses this)
# "edge"  = Sonia through Microsoft's online edge-tts service (nicer, but not licensed for selling)
VERSION = "1.3.0"
SUPPORT_EMAIL = "novasupport96@gmail.com"     # public support inbox (11 Dec)
TTS_ENGINE = "piper"
PIPER_VOICE = "en_GB-cori-high"
VOICE = "en-GB-SoniaNeural"
VOICE_RATE = "+5%"            # a bit quicker than normal
TAMIL_VOICE = "ta-IN-PallaviNeural"
OFFLINE_VOICE = "Zira"        # Windows: Zira (female) or David (male)

# GPU (RTX 4050). Whisper, intent, slots and face run there if it's available, else the CPU.
# The wake word + voice detector always stay on the CPU - they run every 100 ms all day, tiny
# models, and keeping them off the GPU lets it rest between commands.
USE_GPU = True
WHISPER_GPU = "openai/whisper-medium.en"   # 0 / 10 mistakes, 0.4 s on the 4050
WHISPER_CPU = "openai/whisper-base.en"     # what fits on CPU time-wise (~0.7 s, 8% word errors)
WHISPER_GPU_SMALL = "openai/whisper-small.en"   # when the GPU is short on memory (0.4 s, 2% word errors)

# Security (12): when face lock is on, these need my face (blink + turn) before they run
FACE_CHECK_FOR = {"power", "empty_bin", "send_email", "whatsapp"}   # register_face checks by itself

# the brain (16): a small local language model for chat + commands the intent model isn't sure about
USE_BRAIN = True
BRAIN_MODEL = "Qwen/Qwen3.5-9B"               # Apache 2.0, 9B params, 4-bit on the GPU (19 Dec, was Granite 3B)
BRAIN_BACKUP = "ibm-granite/granite-4.1-3b"  # if the 9B isn't there or won't fit
BRAIN_IDLE_MIN = 5                           # unload after 5 idle minutes (frees ~2 GB of GPU for Whisper)

# follow-up conversation (17 Dec): after a reply Nova keeps listening a few seconds, no "Nova" needed
FOLLOW_UP = True
FOLLOW_UP_SECONDS = 5        # how long to wait for me to start talking again
FOLLOW_UP_MAX = 4            # follow-ups in a row before it wants the wake word again
FOLLOW_UP_MIN_CONF = 0.75    # a brand new command (not "and tomorrow?") must be this clear, the TV can talk too
FOLLOW_UP_NEEDS_WAKE = {"power", "lock_pc", "empty_bin", "send_email", "whatsapp", "type_text"}   # never without "Nova"

OWNER_NAME = "gokul"     # "register my face" saves it under this name (11 Dec)
