"""Which device each model runs on. One place, so it's easy to turn the GPU off (config.USE_GPU)."""
import os

# keras' torch backend grabs the GPU by default - the keras models here (wake word CNN) are tiny
# and always on, so keep them on the CPU. Has to be set before keras is imported.
os.environ.setdefault("KERAS_TORCH_DEVICE", "cpu")


def best():
    from assistant import config
    if not config.USE_GPU:
        return "cpu"
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def local_whisper(name):
    from assistant.paths import whisper
    return whisper(name)


def whisper_model():
    """medium.en on the GPU - unless the GPU is nearly full (other notebooks still holding models,
    games, ...). Then Windows starts swapping GPU memory and one Whisper call took 16 s instead of
    0.4 s (10 Dec). small.en is a third of the size and still 2% WER."""
    from assistant import config
    if best() != "cuda":
        return config.WHISPER_CPU
    import torch
    free, total = (x / 2**30 for x in torch.cuda.mem_get_info())
    if getattr(config, "USE_BRAIN", False) and total < 8:
        # 6 GB card: medium.en + the brain + Windows/WebView doesn't fit (10 Dec, brain refused to load
        # with 2.1 GB free). small.en is 1 GB smaller and still 2% word errors - the brain is worth more
        return config.WHISPER_GPU_SMALL if free >= 1.0 else config.WHISPER_CPU
    if free < 1.0:
        print(f"GPU only has {free:.1f} GB free - Whisper on the CPU this time")
        return config.WHISPER_CPU
    if free < 2.5:
        print(f"GPU only has {free:.1f} GB free - using {config.WHISPER_GPU_SMALL} instead")
        return config.WHISPER_GPU_SMALL
    return config.WHISPER_GPU
