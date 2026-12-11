"""Nova - run this to start the assistant.

    python main.py            # the hologram window + voice
    python main.py --no-ui    # voice only, in the terminal
    python main.py --type     # type commands in the terminal (no mic)
"""
import os
import sys

# started from Jupyter, the exe inherits MPLBACKEND=module://matplotlib_inline... which doesn't exist in
# the build -> matplotlib (pulled in by mediapipe) crashes. Nova never shows plots, so plain Agg
os.environ["MPLBACKEND"] = "Agg"

if getattr(sys, "frozen", False) and sys.stdout is None:
    # Nova.exe has no console window - some libraries crash writing progress bars to nowhere
    sys.stdout = sys.stderr = open(os.devnull, "w")

from assistant.core.app import Nova


def typing_mode(nova):
    nova.start()
    print("type a command (empty line to quit)")
    try:
        while True:
            text = input("> ").strip()
            if not text:
                break
            nova.handle_text(text)
    finally:
        nova.stop()


def self_test():
    """Nova.exe --selftest: loads everything, answers 3 harmless typed commands, checks the hologram
    page loads, writes the result to the log and quits. No mic, no camera, no speaker."""
    import time
    import threading
    nova = Nova(speak=False)
    for text in ["what time is it", "tell me a joke", "what's 12 times 7"]:
        nova.think(text)
    from assistant import plugins
    n, groups = plugins.count()
    nova.log(f"selftest plugins: {n} tasks in {len(groups)} groups" + ("" if n >= 800 else "  <-- PLUGINS MISSING"))
    # the models that only load later (on "Nova" / face lock) - load them now, no camera or mic
    import numpy as np
    from assistant.audio.vad import VoiceDetector
    from assistant.face.recognizer import Recognizer
    from assistant.face.liveness import FaceMesh
    VoiceDetector().push(np.zeros(512, dtype=np.float32))
    nova.log(f"selftest face: {Recognizer().known()} enrolled, face mesh {FaceMesh().measure(np.zeros((480, 640, 3), np.uint8))}")
    if nova.brain:
        nova.log(f"selftest brain: {nova.brain.ask('what is the capital of france')}")
        nova.brain.unload()
    import webview
    from assistant.ui.window import PAGE
    w = webview.create_window("Nova test", str(PAGE), hidden=True)
    def check():
        time.sleep(8)
        nova.log("selftest page: " + str(w.evaluate_js("typeof window.nova + ' ' + document.querySelectorAll('canvas').length")))
        w.destroy()
    threading.Thread(target=check, daemon=True).start()
    webview.start(http_server=True, private_mode=True)
    nova.log("selftest done")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        self_test()
    elif "--type" in sys.argv:
        typing_mode(Nova())
    elif "--no-ui" in sys.argv:
        Nova().run()
    else:
        from assistant.ui.window import NovaWindow
        NovaWindow(lambda on_event: Nova(on_event=on_event)).run()
