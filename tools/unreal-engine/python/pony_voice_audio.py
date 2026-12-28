"""#2951: the ponies' ambient sounds from src/audio.js (ponySound: snort, step, shuffle, tear; sfx.nicker), baked per pony
pitch for pony_voice.py with lift_audio.py's primitives and pony_audio.py's band-limited sawtooth. No editor needed
(tests/pony-voice-compare.py bakes them too). TRANSCRIBED holds the SHA-256 of both web bodies: check_web() refuses to
go on when src/audio.js changed.
"""
import hashlib

from lift_audio import Mix
from pony_audio import saw

TRANSCRIBED = {
    "ponySound": "63b136c0597f9cebb4acdbb3646612791ebc5e791e7524ae89742c7ac5666de0",
    "nicker": "969e85718a544ae8f55a001257c79ac5bfbac7169b12f7b96502940ee16b8068",
}
KINDS = ("snort", "nicker", "whinny", "step", "shuffle", "tear")  # the event codes 1 ... 6 of StepVoice
BAKED = ("snort", "nicker", "step", "shuffle", "tear")  # (the whinny is pony_audio.py's)
DURATION = {"snort": 0.55, "nicker": 0.85, "whinny": 1.1, "step": 0.18, "shuffle": 0.5, "tear": 0.16}  # ponySound's `dur`


def web_body(repo, head):
    text = (repo / "src/audio.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index(head)
    return text[start:text.index("\n  },", start)]


def check_web(repo):
    for name, head in (("ponySound", "  ponySound(pos, kind, pitch = 1) {"), ("nicker", "  nicker(pos, pitch = 1) {")):
        if hashlib.sha256(web_body(repo, head).encode()).hexdigest() != TRANSCRIBED[name]:
            raise RuntimeError(f"src/audio.js {name} changed: transcribe it again in pony_voice.py (#2951)")


def bake(kind, pitch, gains):
    """The float samples (-1 ... 1) of ponySound(null, kind, pitch) (sfx.nicker for the nicker), out()'s gain included."""
    if kind == "nicker":  # out(pos, 1)
        m = Mix(0.9, 2188 + round(pitch * 100))
        for i in range(4):
            s = i * 0.12
            saw(m, s, 0.11, (310 - i * 12) * pitch, (270 - i * 12) * pitch, 0.1)
            m.noise(s, 0.1, "bandpass", 800, 1.5, 0.12)
        saw(m, 0.5, 0.35, 400 * pitch, 230 * pitch, 0.08)
        m.noise(0.5, 0.3, "bandpass", 600, 1, 0.1)
        return m.out
    seconds = {"snort": 0.6, "step": 0.2, "shuffle": 0.5, "tear": 0.15}[kind]
    m = Mix(seconds, 2188 + KINDS.index(kind) * 7 + round(pitch * 100))
    if kind == "snort":
        m.noise(0, 0.28, "bandpass", 1500, 0.8, 0.34, attack=0.012)
        m.noise(0, 0.3, "lowpass", 500, 0.7, 0.3, attack=0.02)
        saw(m, 0, 0.22, 190 * pitch, 120 * pitch, 0.05)
        m.noise(0.3, 0.2, "bandpass", 1200, 0.8, 0.2, attack=0.01)
    elif kind == "step":
        m.tone(0, 0.14, 110 * pitch, 55, 0.5)
        m.noise(0, 0.08, "lowpass", 700, 0.7, 0.35)
    elif kind == "shuffle":
        for i in range(3):
            m.noise(i * 0.16, 0.12, "bandpass", 350 + i * 80, 0.9, 0.28)
            m.tone(i * 0.16, 0.1, 95, 60, 0.18)
    else:
        m.noise(0, 0.12, "bandpass", 2200, 1.6, 0.22, attack=0.01)
    return [v * gains[kind] for v in m.out]
