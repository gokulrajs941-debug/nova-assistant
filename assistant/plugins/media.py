"""Media: Spotify, YouTube (in the browser) and VLC controls, plus the microphone.
The core media_control task does play / pause / next with the media keys - these are the app-specific extras."""
import re
import webbrowser
from urllib.parse import quote

from .base import add, task, press, focus, start, after, window_title

# ---- Spotify: its own shortcuts, so Spotify has to be in front ----
SPOTIFY = {
    "spotify_shuffle": (("ctrl", "s"), "Shuffle toggled.", ["spotify shuffle", "shuffle on", "shuffle off", "turn on shuffle", "shuffle my music"]),
    "spotify_repeat": (("ctrl", "r"), "Repeat toggled.", ["spotify repeat", "repeat this song", "repeat on", "loop the song"]),
    "spotify_like": (("alt", "shift", "b"), "Liked it.", ["like this song", "save this song", "add this song to liked songs", "i love this song"]),
    "spotify_volume_up": (("ctrl", "up"), "Spotify louder.", ["spotify volume up", "turn spotify up"]),
    "spotify_volume_down": (("ctrl", "down"), "Spotify quieter.", ["spotify volume down", "turn spotify down"]),
    "spotify_seek_forward": (("shift", "right"), "Skipped ahead.", ["skip ahead in the song", "fast forward the song", "forward a bit"]),
    "spotify_seek_back": (("shift", "left"), "Went back a bit.", ["rewind the song", "go back a bit in the song"]),
    "spotify_search_box": (("ctrl", "k"), "Search is open in Spotify.", ["open spotify search"]),
}


def make_spotify(keys, reply):
    def go(text):
        if not focus("Spotify"):
            return "Spotify isn't open. Say: open spotify."
        press(*keys)
        return reply
    return go


for name, (keys, reply, says) in SPOTIFY.items():
    add(name, make_spotify(keys, reply), says, "media", does=("keys", "spotify", "+".join(keys)))


@task("spotify_liked_songs", "play my liked songs", "open my liked songs on spotify", "my favourite songs", group="media")
def spotify_liked_songs(text):
    start("spotify:collection:tracks")
    return "Opening your liked songs."


@task("spotify_search_song", "find a song on spotify", "look for interstellar soundtrack on spotify",
      "spotify search for arijit singh", group="media")
def spotify_search_song(text):
    q = re.sub(r"\b(find|look for|search for|search|on spotify|spotify|a song|song|for)\b", " ", text.lower())
    q = re.sub(r"\s+", " ", q).strip(" .?!")
    if not q:
        return "Which song?"
    start(f"spotify:search:{quote(q)}")
    return f"Searching Spotify for {q}."


@task("spotify_mood", "play focus music", "play lofi", "play sleep music", "play workout music", "play rain sounds",
      "play something relaxing", "play party music", group="media")
def spotify_mood(text):
    low = text.lower()
    moods = {"focus": "deep focus", "study": "deep focus", "lofi": "lofi beats", "sleep": "sleep",
             "rain": "rain sounds", "workout": "workout", "gym": "workout", "relax": "chill", "chill": "chill",
             "party": "party hits", "happy": "happy hits", "sad": "sad songs", "tamil": "tamil hits",
             "hindi": "bollywood hits", "white noise": "white noise"}
    q = next((v for k, v in moods.items() if k in low), "chill")
    start(f"spotify:search:{quote(q + ' playlist')}")
    return f"Opening {q} playlists on Spotify."


# ---- YouTube in the browser: YouTube's own keys, so its tab must be the one in front ----
YOUTUBE = {
    "youtube_pause": (("k",), "Done.", ["pause the video", "play the video", "pause youtube", "resume the video"]),
    "youtube_forward": (("l",), "Skipped 10 seconds.", ["skip 10 seconds", "forward 10 seconds", "skip ahead in the video"]),
    "youtube_back": (("j",), "Back 10 seconds.", ["go back 10 seconds", "rewind the video", "rewind 10 seconds"]),
    "youtube_fullscreen": (("f",), "Done.", ["full screen the video", "youtube full screen", "make the video big"]),
    "youtube_captions": (("c",), "Captions toggled.", ["turn on captions", "turn on subtitles", "subtitles off", "captions off"]),
    "youtube_mute": (("m",), "Done.", ["mute the video", "unmute the video", "mute youtube"]),
    "youtube_next": (("shift", "n"), "Next video.", ["next video", "skip this video", "play the next video"]),
    "youtube_faster": (("shift", "period"), "Faster.", ["speed up the video", "play it faster", "1.5x speed"]),
    "youtube_slower": (("shift", "comma"), "Slower.", ["slow down the video", "play it slower", "normal speed"]),
    "youtube_theater": (("t",), "Theatre mode.", ["theatre mode", "theater mode", "bigger video player"]),
    "youtube_restart": (("0",), "From the start.", ["restart the video", "play from the beginning", "start the video again"]),
}


def make_youtube(keys, reply):
    def go(text):
        if "youtube" not in window_title().lower() and not focus("YouTube"):
            return "I can't find a YouTube tab."
        press(*keys)
        return reply
    return go


for name, (keys, reply, says) in YOUTUBE.items():
    add(name, make_youtube(keys, reply), says, "media", does=("keys", "youtube", "+".join(keys)))


@task("youtube_trending", "what's trending on youtube", "open youtube trending", group="media")
def youtube_trending(text):
    webbrowser.open("https://www.youtube.com/feed/trending")
    return "Opening YouTube trending."


@task("youtube_history", "open my youtube history", "videos i watched", group="media")
def youtube_history(text):
    webbrowser.open("https://www.youtube.com/feed/history")
    return "Opening your watch history."


@task("youtube_watch_later", "open watch later", "my youtube watch later list", group="media")
def youtube_watch_later(text):
    webbrowser.open("https://www.youtube.com/playlist?list=WL")
    return "Opening Watch Later."


# ---- VLC ----
VLC = {
    "vlc_pause": (("space",), "Done.", ["pause vlc", "play vlc", "pause the movie", "resume the movie"]),
    "vlc_fullscreen": (("f",), "Done.", ["vlc full screen", "full screen the movie"]),
    "vlc_forward": (("alt", "right"), "Skipped 10 seconds.", ["skip ahead in the movie", "forward the movie"]),
    "vlc_back": (("alt", "left"), "Back 10 seconds.", ["rewind the movie", "go back in the movie"]),
    "vlc_forward_minute": (("ctrl", "right"), "Skipped a minute.", ["skip a minute", "forward one minute"]),
    "vlc_subtitles": (("v",), "Subtitles changed.", ["vlc subtitles", "change the subtitles", "subtitles on in vlc"]),
    "vlc_audio_track": (("b",), "Audio track changed.", ["change the audio track", "switch the movie language"]),
    "vlc_faster": (("plus",), "Faster.", ["speed up the movie", "vlc faster"]),
    "vlc_slower": (("minus",), "Slower.", ["slow down the movie", "vlc slower"]),
    "vlc_next": (("n",), "Next.", ["next episode", "next file in vlc"]),
    "vlc_stop": (("s",), "Stopped.", ["stop vlc", "stop the movie"]),
}


def make_vlc(keys, reply):
    def go(text):
        if not focus("VLC media player"):
            return "VLC isn't open."
        press(*keys)
        return reply
    return go


for name, (keys, reply, says) in VLC.items():
    add(name, make_vlc(keys, reply), says, "media", does=("keys", "vlc", "+".join(keys)))


# ---- microphone ----
def mic():
    from pycaw.pycaw import AudioUtilities
    dev = AudioUtilities.GetMicrophone()
    if dev is None:
        return None
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import IAudioEndpointVolume
    return dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)


@task("mic_mute", "mute my microphone", "turn off my mic", "unmute my microphone", "turn my mic back on",
      group="media", confirm=True, question="If I mute the mic I can't hear you until you unmute it by typing. Okay?")
def mic_mute(text):
    m = mic()
    if m is None:
        return "I can't find a microphone."
    on = bool(re.search(r"\bunmute\b|\bback on\b|\bturn on\b", text.lower()))
    m.SetMute(0 if on else 1, None)
    return "Mic on." if on else "Mic muted. Type 'unmute my microphone' in my window to turn it back on."


@task("mic_level", "how loud is my microphone", "microphone level", "is my mic muted", group="media", safe=True)
def mic_level(text):
    m = mic()
    if m is None:
        return "I can't find a microphone."
    return f"Your mic is {'muted' if m.GetMute() else 'on'}, at {m.GetMasterVolumeLevelScalar() * 100:.0f} percent."
