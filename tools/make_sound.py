"""Generate sounds/pdapraetor/: what the PDA's themes play between destinations (skin role `cue`, sndinfo.txt).

Run: python tools/make_sound.py [name...]   (needs numpy; no names makes all)

| Sound | For     | Is                                                                             |
| burn  | PRAETOR | a page catching: a draw of air, a flare and a low thump, then embers crackling |

Each sound seeds its own generator from its name, so one made alone matches a full run.
"""
import os
import sys
import wave

import numpy as np

RATE = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sounds", "pdapraetor")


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


def write(name, x, rms):
    """`rms` of the loudest tenth of a second: loudness is what carries over a game."""
    assert np.isfinite(x).all(), name
    x = band(x, 40, 16000)
    n = int(RATE * 0.1)
    loud = np.sqrt(np.convolve(x * x, np.ones(n) / n, "same").max())
    x = np.tanh(x * rms / loud * 1.1)
    end = np.minimum(1, np.arange(len(x), 0, -1) / (RATE * 0.04))
    x *= end * min(1, 0.95 / abs(x).max())
    os.makedirs(OUT, exist_ok=True)
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print("%-7s %.2f s" % (name, len(x) / RATE))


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


ALL = (burn,)

if __name__ == "__main__":
    want = set(sys.argv[1:])
    for f in ALL:
        if not want or f.__name__ in want:
            f()
