"""Split tools/art/*.gif into PNG frames in graphics/ (GZDoom reads no GIF).

Run: python tools/make_notice.py [--all]. Prints NOTE_FRAMES, NOTE_MS and NOTE_ASPECT for pda_classes/temporal/temporal.zs.
"""
import os
import sys

try:
    from PIL import Image, ImageSequence
except ImportError:
    sys.path.insert(0, "E:/tmp/pylibs")
    from PIL import Image, ImageSequence

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.normpath(os.path.join(HERE, ".."))
OUTDIR = os.path.join(MOD, "graphics")

# Flat background of both gifs; they have no transparency index. Keyed to alpha 0.
KEY = (192, 199, 192)

# source gif -> lump stem. The tt_ prefix avoids lump collisions with other mods.
SOURCES = {
    "doomspinskullbox.gif": "tt_spin",
    "doomplayerwalkleft.gif": "tt_walk",
}

SHIP = "doomspinskullbox.gif"


def split(gif, stem):
    src = os.path.join(HERE, "art", gif)
    if not os.path.isfile(src):
        raise SystemExit("no %s" % src)

    os.makedirs(OUTDIR, exist_ok=True)

    im = Image.open(src)
    n = 0
    durations = []
    w, h = im.size

    for frame in ImageSequence.Iterator(im):
        rgba = frame.convert("RGBA")
        px = rgba.load()
        w, h = rgba.size

        keyed = 0
        for y in range(h):
            for x in range(w):
                r, g, b, _a = px[x, y]
                if (r, g, b) == KEY:
                    px[x, y] = (0, 0, 0, 0)
                    keyed += 1

        name = "%s%d.png" % (stem, n)
        rgba.save(os.path.join(OUTDIR, name))
        durations.append(frame.info.get("duration", 0))
        print("  %-16s %dx%d  %d transparent" % (name, w, h, keyed))
        n += 1

    mean = sum(durations) // max(1, len(durations))
    print("  %d frames, %s ms -> mean %d" % (n, durations, mean))
    print("  pda_classes/temporal/temporal.zs wants: NOTE_FRAMES %d, NOTE_MS %d, "
          "NOTE_ASPECT %.4f" % (n, mean, w / float(h)))
    return n


def main():
    todo = SOURCES.items() if "--all" in sys.argv else [(SHIP, SOURCES[SHIP])]
    for gif, stem in todo:
        print("%s -> %s*" % (gif, stem))
        split(gif, stem)
        print()


if __name__ == "__main__":
    main()
