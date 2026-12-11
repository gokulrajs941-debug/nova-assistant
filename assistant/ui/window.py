"""Nova's hologram screen (13): the approved nova.html in a desktop window (PyWebView, which uses
Edge WebView2 on Windows - already part of Windows 11).

Python -> screen: window.evaluate_js("nova.say(...)") etc, through the page's window.nova bridge
Screen -> Python: typed commands call pywebview.api.handle_command(text) -> Api.handle_command

    python main.py            # opens this
"""
import json
import threading
from pathlib import Path

import webview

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


class NovaWindow:
    def __init__(self, nova_factory, hidden=False):
        self.nova = None
        self.factory = nova_factory
        self.from_ui = False
        self.window = webview.create_window("Nova", str(PAGE), js_api=Api(self), width=1280, height=800,
                                            min_size=(800, 520), background_color="#000000", hidden=hidden)
        self.window.events.loaded += self.on_loaded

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
        elif kind == "face":
            self.js("faceResult", bool(data.get("name")), (data.get("name") or "").title())

    def on_loaded(self):
        # models take ~10 s to load - the orb is already up and animating while that happens
        self.js("toast", "Loading Nova...")
        threading.Thread(target=self.background, daemon=True).start()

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
