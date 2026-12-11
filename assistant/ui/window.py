"""Nova's hologram screen (13): the approved nova.html in a desktop window (PyWebView, which uses
Edge WebView2 on Windows - already part of Windows 11).

Python -> screen: window.evaluate_js("nova.say(...)") etc, through the page's window.nova bridge
Screen -> Python: typed commands call pywebview.api.handle_command(text) -> Api.handle_command

    python main.py            # opens this
"""
import json
import threading
from pathlib import Path

import psutil
import webview

from assistant.ui import bridge

PAGE = Path(__file__).with_name("nova.html")


class Api:
    """what the page can call (pywebview.api.*)"""

    def __init__(self, app):
        self._app = app

    def handle_command(self, text):
        # typed in the window: the page already shows my message and will show + animate the reply,
        # so here it's just think, then speak in the background (Sonia, not the browser voice)
        if self._app.nova is None:
            return {"text": "Still waking up, give me a few seconds."}
        self._app.from_ui = True
        try:
            reply = self._app.nova.think(text)
        finally:
            self._app.from_ui = False
        if reply and self._app.nova.speaker:
            threading.Thread(target=self._app.nova.speaker.say, args=(reply,), daemon=True).start()
        return {"text": reply or "Sorry, I didn't get that."}

    def face_scan(self):
        # the face button on the screen: the real camera + liveness check, same as saying "who am i"
        if self._app.nova is None:
            print("face button: Nova is still loading")
            return False
        self._app.nova.log("      (face button pressed)")
        threading.Thread(target=self._app.nova.handle_text, args=("who am i",), daemon=True).start()
        return True


class NovaWindow:
    def __init__(self, nova_factory, hidden=False):
        self.nova = None
        self.factory = nova_factory
        self.from_ui = False
        # ?v=<file time>: WebView2 kept serving the old page from its cache after nova.html changed (11 Dec)
        url = str(PAGE) + "?v=" + str(int(PAGE.stat().st_mtime))
        self.window = webview.create_window("Nova", url, js_api=Api(self), width=1280, height=800,
                                            min_size=(800, 520), background_color="#000000", hidden=hidden)
        self.window.events.loaded += self.on_loaded
        self.sending_frame = False
        bridge.HOOK = self.js           # tasks like "ember theme" or "start focus" change the screen through this
        from assistant.face import guard
        guard.ON_FRAME = self.face_frame
        guard.ON_DONE = lambda name: self.js("faceResult", bool(name), (name or "").title())

    def face_frame(self, url):
        # the camera loop must not wait on the window, so drop a frame if the last one is still on its way
        if self.sending_frame:
            return
        self.sending_frame = True

        def go():
            try:
                self.js("faceLive", url)
            finally:
                self.sending_frame = False
        threading.Thread(target=go, daemon=True).start()

    def status_loop(self):
        # real numbers for the System panel every 2 seconds
        psutil.cpu_percent()
        while True:
            try:
                bat = psutil.sensors_battery()
                self.js("status", {"cpu": psutil.cpu_percent(), "ram": psutil.virtual_memory().percent,
                                   "battery": round(bat.percent) if bat else None,
                                   "charging": bool(bat.power_plugged) if bat else None})
            except Exception:
                pass
            threading.Event().wait(2)

    def js(self, call, *args):
        try:
            self.window.evaluate_js(f"window.nova && nova.{call}({', '.join(json.dumps(a) for a in args)})")
        except Exception:
            pass        # window closing

    def on_event(self, kind, data):
        if kind == "state":
            {"listening": lambda: self.js("listen"), "thinking": lambda: self.js("think"),
             "idle": lambda: self.js("idle"), "face_scan": lambda: self.js("faceScan")}.get(data, lambda: None)()
        elif kind == "heard" and not self.from_ui:
            self.js("heard", data)
        elif kind == "reply" and not self.from_ui:
            self.js("say", data)
        # the face result comes from guard.ON_DONE, for every face check (voice, button or face lock)

    def on_loaded(self):
        # models take ~10 s to load - the orb is already up and animating while that happens
        self.js("toast", "Loading Nova...")
        threading.Thread(target=self.background, daemon=True).start()
        threading.Thread(target=self.status_loop, daemon=True).start()

    def background(self):
        self.nova = self.factory(on_event=self.on_event)
        self.js("toast", "Nova is listening. Say Nova.")
        self.nova.start()
        self.nova.log("mic on - say Nova")
        try:
            self.nova.listen(self.nova.mic())
        except Exception as e:
            self.nova.log(f"mic stopped: {type(e).__name__}: {e}")
            self.js("toast", f"Mic stopped: {e}")

    def run(self):
        # http_server: the page loads three.js from lib/ as modules, which browsers refuse over file://
        webview.start(private_mode=False, http_server=True)     # private_mode off keeps localStorage (quality, chat)
        if self.nova:
            self.nova.stop()
