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
from assistant.core.users import Users, user_id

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
        if self._app.locked:
            return {"text": "I'm locked. Look at the camera or use your PIN first."}
        self._app.from_ui = True
        try:
            reply = self._app.nova.think(text)
        finally:
            self._app.from_ui = False
        if reply and self._app.nova.speaker:
            threading.Thread(target=self._app.nova.speaker.say, args=(reply,), daemon=True).start()
        return {"text": reply or "Sorry, I didn't get that."}

    # ---- first run + login (assistant/core/users.py). nothing here leaves the PC ----

    def gate(self):
        """what the page should show at start: setup, login or nothing"""
        u = self._app.users
        if u.needs_setup():
            return {"show": "setup"}
        if self._app.locked:
            return {"show": "login", "people": u.people()}
        return {"show": "none", "people": u.people(), "me": u.current}

    def add_person(self, name, pin):
        u = self._app.users
        # only the first person, or someone already logged in, can add people
        if not u.needs_setup() and (self._app.locked or u.current is None):
            return {"ok": False, "msg": "Log in first, then add a person."}
        uid, msg = u.add(name, pin)
        if not uid:
            return {"ok": False, "msg": msg}
        from assistant.face.recognizer import FACES_DIR
        has_face = (FACES_DIR / f"{uid}.npy").exists()
        if u.current is None:
            u.current = uid
        return {"ok": True, "uid": uid, "name": u.data["people"][uid]["name"], "has_face": has_face}

    def remove_person(self, uid):
        """Settings -> People -> Remove: deletes that person's face template, PIN and settings (privacy policy)"""
        u = self._app.users
        if self._app.locked or u.current is None or uid not in u.data["people"]:
            return {"ok": False, "msg": "Unlock Nova first."}
        name = u.data["people"][uid]["name"]
        me = uid == u.current
        u.remove(uid)
        try:
            from assistant.face.guard import models
            models()[1].templates.pop(uid, None)      # forget the loaded copy too
        except Exception:
            pass
        msg = f"      (removed person: {uid})"
        self._app.nova.log(msg) if self._app.nova else print(msg)
        if me:
            if u.needs_setup():
                self._app.locked, u.current = False, None
                self._app.js("showGate", {"show": "setup", "people": {}})
            else:
                self._app.lock()
        return {"ok": True, "msg": f"{name} was removed from this PC.", "me": me}

    def update_my_face(self):
        """Settings -> Update my face: new pictures from this webcam, mixed into the old template"""
        u = self._app.users
        if self._app.locked or not u.current:
            return False
        return self.learn_face(u.current, mix=True)

    def learn_face(self, uid, mix=False):
        """the camera takes ~20 pictures of whoever is in front of it and saves their face template"""
        u = self._app.users
        if uid not in u.data["people"] or self._app.locked:
            return False

        def go():
            from assistant.face.guard import grab_faces, models
            from assistant.actions.face import camera
            try:
                self._app.js("faceScan")
                crops = grab_faces(camera(), n=20, seconds=15, live=self._app.face_frame)
                if len(crops) < 10:
                    self._app.js("faceLearned", False, "I couldn't get a clear look. Sit in good light with one face in view and try again.")
                    return
                rec = models()[1]
                old = rec.templates.get(uid) if mix else None
                new = rec.enroll(uid, crops)
                if old is not None and old.shape == new.shape:
                    # half old (many photos, other light) + half today's webcam
                    t = old + new
                    rec.save_template(uid, t)
                self._app.js("faceLearned", True, "Got it. I'll know your face from now on.")
            except Exception as e:
                self._app.js("faceLearned", False, f"The camera didn't work: {e}")
            finally:
                self._app.js("faceResult", True, "")
        threading.Thread(target=go, daemon=True).start()
        return True

    def login_face(self):
        def go():
            from assistant.face.guard import verify, models
            from assistant.actions.face import camera
            try:
                if not models()[1].known():
                    self._app.js("loginFailed", "No face is set up yet. Use your PIN.")
                    return
                name, why = verify(camera(), on_prompt=lambda t: self._app.js("loginPrompt", t))
                st = getattr(verify, "stats", {})
                n = st.get("names", [])
                msg = (f"      (face login: {name or why} | {len(n)} faces, {sum(x != 'unknown' for x in n)} matched, "
                       f"best score {max(st.get('scores') or [0]):.2f})")
                self._app.nova.log(msg) if self._app.nova else print(msg)
                if name and self._app.users.face_ok(name):
                    self._app.unlock()
                else:
                    self._app.js("loginFailed", {"no camera": "I can't open the camera. Use your PIN.",
                                            "not live": "I need you to blink or move a little. Try again.",
                                            "more than one face": "Just one face, please."}
                            .get(why, "I don't recognise this face. Try again or use your PIN."))
            except Exception as e:
                self._app.js("loginFailed", f"Face check failed: {e}")
        threading.Thread(target=go, daemon=True).start()
        return True

    def login_pin(self, uid, pin):
        ok, msg = self._app.users.check_pin(uid, str(pin))
        if ok:
            self._app.unlock()
        return {"ok": ok, "msg": msg}

    def help_info(self):
        from .. import config
        return {"version": config.VERSION, "email": config.SUPPORT_EMAIL}

    def contact_support(self):
        """opens the mail app with a new email to support - nothing is sent, the person writes and sends it"""
        import os, platform
        from urllib.parse import quote
        from .. import config
        body = (f"Hi Nova support,\n\nWhat happened:\n\n\n---\nNova {config.VERSION} | "
                f"Windows {platform.release()} ({platform.version()})\n")
        try:
            os.startfile(f"mailto:{config.SUPPORT_EMAIL}?subject={quote('Nova help')}&body={quote(body)}")
            return True
        except OSError:
            return False        # no mail app set up - the page shows the address to copy instead

    def lock_now(self):
        self._app.lock()
        return True

    def set_theme(self, name):
        u = self._app.users
        if u.current:
            u.set(u.current, "theme", str(name))
        return True

    def face_scan(self):
        # the face button on the screen: the real camera + liveness check, same as saying "who am i"
        if self._app.locked:
            return self.login_face()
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
        self.users = Users()
        self.locked = not self.users.needs_setup()      # people set up -> log in first
        self.closed = False
        # ?v=<file time>: WebView2 kept serving the old page from its cache after nova.html changed (11 Dec)
        url = str(PAGE) + "?v=" + str(int(PAGE.stat().st_mtime))
        self.window = webview.create_window("Nova", url, js_api=Api(self), width=1280, height=800,
                                            min_size=(800, 520), background_color="#000000", hidden=hidden)
        self.window.events.loaded += self.on_loaded
        self.window.events.closing += lambda: setattr(self, "closed", True)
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
        if self.closed:
            return          # window is gone - pywebview would print a long "destination thread" error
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

    def unlock(self):
        self.locked = False
        if self.nova:
            self.nova.locked = False
        uid = self.users.current
        p = self.users.data["people"].get(uid, {})
        self.js("unlocked", p.get("name", ""), p.get("theme", "aurora"))
        if self.nova:
            self.nova.log(f"      (unlocked: {uid})")

    def lock(self):
        self.locked, self.users.current = True, None
        if self.nova:
            self.nova.locked = True
            self.nova.log("      (locked)")
        self.js("showGate", {"show": "login", "people": self.users.people()})

    def background(self):
        self.nova = self.factory(on_event=self.on_event)
        self.nova.locked = self.locked              # voice commands wait for the login too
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
