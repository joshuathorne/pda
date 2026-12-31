"""Generate the sounds of the PDA's themes (sndinfo.txt): PRAETOR's page change (skin role `cue`) in
sounds/pdapraetor/, and EMPLOYEE DATA DEVICE's menu sounds (role `soundSet`, PDA_Sound) in sounds/pdaedd/.

Run: python tools/make_sound.py [name...]   (needs numpy; no names makes all)

| Sound     | For     | Plays for                 | Is                                                               |
| burn      | PRAETOR | a destination change      | a page catching: a draw of air, a flare and a low thump, then embers crackling |
| tick      | EDD     | intermission/tick         | a blip, the quietest: lists step with it                        |
| cursor    | EDD     | menu/cursor               | a blip a little lower and longer                                 |
| change    | EDD     | menu/change               | two blips stepping up                                            |
| choose    | EDD     | menu/choose               | a beep up a fifth                                                |
| advance   | EDD     | menu/advance              | the same, higher and quicker                                     |
| backup    | EDD     | menu/backup               | a beep down a fifth                                              |
| clear     | EDD     | menu/clear                | a beep sliding down                                              |
| invalid   | EDD     | menu/invalid              | two low square beeps                                             |
| paststats | EDD     | intermission/paststats    | three notes up, ringing                                          |
| nextstage | EDD     | intermission/nextstage    | two notes up, ringing                                            |

EMPLOYEE DATA DEVICE's are beeps at -18 to -24 dBFS over their loudest tenth of a second, where Doom's pistol, which
plays for intermission/tick, menu/choose and menu/advance, is -9.4. Each sound seeds its own generator from its name,
so one made alone matches a full run.
"""
import os
import sys
import wave

import numpy as np

RATE = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
SOUNDS = os.path.join(HERE, "..", "sounds")


def span(secs):
    return np.arange(int(RATE * secs)) / RATE


def band(x, lo, hi, soft=0.35):
    """x between two frequencies, with soft shoulders."""
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    up = 1 / (1 + (lo / np.maximum(f, 1)) ** (2 / soft)) if lo else 1
    dn = 1 / (1 + (f / hi) ** (2 / soft))
    return np.fft.irfft(np.fft.rfft(x) * up * dn, len(x))


def air(t, lo, hi):
    x = band(rng.standard_normal(len(t)), lo, hi)
    return x / x.std()


def bump(t, at, rise, fall):
    """An envelope: up over `rise` seconds to 1 at `at`, down over `fall`."""
    return np.where(t < at, np.exp(-((t - at) / rise) ** 2), np.exp(-np.maximum(0, t - at) / fall))


def add(x, at, y):
    i = int(at * RATE)
    n = min(len(y), len(x) - i)
    if n > 0:
        x[i:i + n] += y[:n]


def write(name, x, rms, folder="pdapraetor"):
    """`rms` of the loudest tenth of a second: loudness is what carries over a game."""
    assert np.isfinite(x).all(), name
    x = band(x, 40, 16000)
    n = int(RATE * 0.1)
    loud = np.sqrt(np.convolve(x * x, np.ones(n) / n, "same").max())
    x = np.tanh(x * rms / loud * 1.1)
    end = np.minimum(1, np.arange(len(x), 0, -1) / (RATE * 0.04))
    x *= end * min(1, 0.95 / abs(x).max())
    out = os.path.join(SOUNDS, folder)
    os.makedirs(out, exist_ok=True)
    with wave.open(os.path.join(out, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print("%-9s %.3f s" % (name, len(x) / RATE))


def seed(name):
    """A generator of the sound's own, from its name."""
    global rng
    rng = np.random.default_rng(sum(ord(c) * 131 ** i for i, c in enumerate(name)) % (2 ** 32))


def grain(lo, gain):
    """One crackle of dry paper: a millisecond or two of bright noise, struck and gone. Never a tone,
    which reads as a drop of water."""
    u = span(0.0006 + 0.0024 * rng.random())
    return air(u, lo, 12000) * np.exp(-u * (900 + 1800 * rng.random())) * gain


def burn():
    seed("burn")
    t = span(0.7)
    # It catches: air drawn in, then the flare over the first tenth of the char.
    x = air(t, 160, 2400) * bump(t, 0.10, 0.05, 0.20) * 0.9
    x += air(t, 2200, 9000) * bump(t, 0.14, 0.05, 0.16) * 0.22
    # A low thump as it goes up.
    u = span(0.3)
    add(x, 0.05, np.sin(2 * np.pi * (50 + 42 * np.exp(-u * 24)) * u) * np.exp(-u * 15) * 0.9)
    # The embers crackle while the page burns through (0.45 s at turnPace 2).
    for _ in range(80):
        add(x, abs(rng.normal(0.28, 0.13)), grain(1400, 0.4 + rng.random()))
    write("burn", x, 0.16)


# --- EMPLOYEE DATA DEVICE ------------------------------------------------------------------------------------------
def db(v):
    return 10 ** (v / 20)


def tone(f, dur, ring=0.0, glide=0.0, square=False):
    """A beep of `dur` seconds at `f` Hz: a 1.5 ms rise, held, then a 6 ms fall; `ring` seconds of decay after it.
    `glide` bends the pitch by that fraction over the beep. `square` adds odd harmonics for a buzzer's edge."""
    u = span(dur + ring + 0.008)
    hz = f * (1 + glide * np.clip(u / dur, 0, 1))
    ph = 2 * np.pi * np.cumsum(hz) / RATE
    x = np.sin(ph) + 0.12 * np.sin(2 * ph)
    if square:
        x = np.sin(ph) + 0.33 * np.sin(3 * ph) + 0.18 * np.sin(5 * ph)
    rise = np.clip(u / 0.0015, 0, 1)
    env = np.where(u < dur, 1.0, np.exp(-(u - dur) / ring) if ring else 0.0)
    fall = np.clip((dur + ring + 0.006 - u) / 0.006, 0, 1)
    return x * rise * env * fall


def beeps(name, notes, level):
    """`notes`: (start, Hz, length, ring, glide, square) each; `level` in dBFS over the loudest tenth of a second.
    A tail of silence keeps the fade write() lays over the last 40 ms off the beeps."""
    seed(name)
    end = max(a + d + r for a, _, d, r, _, _ in notes) + 0.06
    x = np.zeros(int(RATE * end))
    for a, f, d, r, g, sq in notes:
        add(x, a, tone(f, d, r, g, sq))
    write(name, x, db(level), "pdaedd")


def tick():
    beeps("tick", [(0, 2350, 0.012, 0.006, 0, False)], -24)


def cursor():
    beeps("cursor", [(0, 1760, 0.024, 0.010, -0.03, False)], -23)


def change():
    beeps("change", [(0, 1480, 0.018, 0.006, 0, False), (0.032, 1976, 0.018, 0.008, 0, False)], -22)


def choose():
    beeps("choose", [(0, 1318, 0.040, 0.006, 0, False), (0.052, 1976, 0.060, 0.030, 0, False)], -19)


def advance():
    beeps("advance", [(0, 1568, 0.030, 0.006, 0, False), (0.040, 2349, 0.050, 0.026, 0, False)], -19.5)


def backup():
    beeps("backup", [(0, 1976, 0.036, 0.006, 0, False), (0.048, 1318, 0.056, 0.026, 0, False)], -21)


def clear():
    beeps("clear", [(0, 1760, 0.080, 0.020, -0.40, False)], -21)


def invalid():
    beeps("invalid", [(0, 392, 0.070, 0.008, 0, True), (0.110, 370, 0.080, 0.012, 0, True)], -20)


def paststats():
    beeps("paststats", [(0, 1046, 0.050, 0.080, 0, False), (0.070, 1318, 0.050, 0.080, 0, False),
                        (0.140, 1568, 0.070, 0.160, 0, False)], -18)


def nextstage():
    beeps("nextstage", [(0, 1318, 0.050, 0.060, 0, False), (0.075, 1976, 0.080, 0.180, 0, False)], -18)


ALL = (burn, tick, cursor, change, choose, advance, backup, clear, invalid, paststats, nextstage)

if __name__ == "__main__":
    want = set(sys.argv[1:])
    for f in ALL:
        if not want or f.__name__ in want:
            f()
