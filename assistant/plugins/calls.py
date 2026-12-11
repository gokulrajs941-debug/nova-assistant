"""Messages: control a call by voice - Zoom, Teams and Google Meet use different keys for the same things."""
from .base import app_keys

ZOOM = {
    "zoom_mute": (("alt", "a"), "Done.", ["mute me on zoom", "unmute me on zoom", "zoom mute"]),
    "zoom_video": (("alt", "v"), "Camera toggled.", ["turn my camera off on zoom", "zoom video on", "zoom camera"]),
    "zoom_share": (("alt", "s"), "Share screen.", ["share my screen on zoom", "zoom screen share"]),
    "zoom_stop_share": (("alt", "shift", "s"), "Stopped sharing.", ["stop sharing on zoom"]),
    "zoom_chat": (("alt", "h"), "Chat.", ["open the zoom chat", "zoom chat"]),
    "zoom_participants": (("alt", "u"), "Participants.", ["show participants on zoom", "zoom participants list"]),
    "zoom_raise_hand": (("alt", "y"), "Hand raised.", ["raise my hand on zoom", "lower my hand on zoom"]),
    "zoom_record": (("alt", "r"), "Recording toggled.", ["record the zoom meeting", "stop recording zoom"]),
    "zoom_gallery": (("alt", "f2"), "Gallery view.", ["zoom gallery view", "see everyone on zoom"]),
    "zoom_speaker_view": (("alt", "f1"), "Speaker view.", ["zoom speaker view"]),
    "zoom_leave": (("alt", "q"), "Leaving - confirm on screen.", ["leave the zoom meeting", "end the zoom call"]),
}
TEAMS = {
    "teams_mute": (("ctrl", "shift", "m"), "Done.", ["mute me on teams", "unmute me on teams", "teams mute"]),
    "teams_video": (("ctrl", "shift", "o"), "Camera toggled.", ["turn my camera off on teams", "teams camera"]),
    "teams_raise_hand": (("ctrl", "shift", "k"), "Hand raised.", ["raise my hand on teams", "lower my hand on teams"]),
    "teams_share": (("ctrl", "shift", "e"), "Share.", ["share my screen on teams", "teams screen share"]),
    "teams_leave": (("ctrl", "shift", "h"), "Left the call.", ["leave the teams call", "hang up teams"]),
    "teams_accept_video": (("ctrl", "shift", "a"), "Answered with video.", ["answer the teams call with video"]),
    "teams_accept_audio": (("ctrl", "shift", "s"), "Answered.", ["answer the teams call", "pick up the teams call"]),
    "teams_decline": (("ctrl", "shift", "d"), "Declined.", ["decline the teams call", "reject the call"]),
    "teams_search": (("ctrl", "e"), "Search.", ["search teams", "find a message in teams"]),
    "teams_new_chat": (("ctrl", "n"), "New chat.", ["new teams chat", "start a chat in teams"]),
}
MEET = {
    "meet_mute": (("ctrl", "d"), "Done.", ["mute me on meet", "unmute me on google meet"]),
    "meet_video": (("ctrl", "e"), "Camera toggled.", ["turn my camera off on meet", "google meet camera"]),
    "meet_raise_hand": (("ctrl", "alt", "h"), "Hand raised.", ["raise my hand on meet", "lower my hand on google meet"]),
    "meet_captions": (("c",), "Captions toggled.", ["captions on google meet", "meet subtitles"]),
    "meet_chat": (("ctrl", "alt", "c"), "Chat.", ["open the meet chat", "google meet chat"]),
    "meet_people": (("ctrl", "alt", "p"), "People.", ["show people on google meet", "google meet participants list"]),
}

app_keys("Zoom", ["Zoom Meeting", "Zoom Workplace", "Zoom"], ZOOM, "messages", "Say: open zoom.")
app_keys("Teams", ["Microsoft Teams", "| Microsoft Teams"], TEAMS, "messages", "Say: open teams.")
app_keys("Google Meet", ["Meet -", "Google Meet"], MEET, "messages")
