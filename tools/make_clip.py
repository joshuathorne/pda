"""Convert video files to the .ivf clips a SKILLS page plays (VIDEO block).

    python tools/make_clip.py VIDEO_OR_FOLDER... [-o OUTDIR] [--start S] [--end S]
                              [--crop W:H:X:Y] [--width 960] [--fps 30] [--rate 1500k]

A folder converts every video in it. Each clip keeps its file's name, in lower case with _ for
spaces, and goes to this mod's clips/ unless -o names another folder. --start, --end and --crop
apply to every file given. Needs an ffmpeg with libvpx.
"""
import argparse
import glob
import os
import re
import shutil
import struct
import subprocess
import sys

MOD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
VIDEO = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v")
WINGET = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\*FFmpeg*\*\bin\ffmpeg.exe")


def find_ffmpeg():
    for exe in [shutil.which("ffmpeg")] + sorted(glob.glob(WINGET)):
        if exe:
            listed = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
            if re.search(r"\blibvpx\b", listed):
                return exe
    sys.exit("No ffmpeg with libvpx found. Install one: winget install BtbN.FFmpeg.GPL.Shared.7.1")


def sources(paths):
    for p in paths:
        if os.path.isdir(p):
            found = sorted(f for f in os.listdir(p) if f.lower().endswith(VIDEO))
            if not found:
                sys.exit("No videos in " + p)
            for f in found:
                yield os.path.join(p, f)
        elif os.path.isfile(p):
            yield p
        else:
            sys.exit("Not found: " + p)


def convert(ffmpeg, src, dst, args):
    cut = []
    if args.start is not None:
        cut += ["-ss", str(args.start)]
    if args.end is not None:
        cut += ["-t", str(args.end - (args.start or 0))]

    # The engine reads BT.601 colour; captures are BT.709.
    chain = ["crop=" + args.crop] if args.crop else []
    chain += ["fps=%d" % args.fps,
              "scale='min(%d,iw)':-2:flags=lanczos:out_color_matrix=bt601:out_range=tv" % args.width,
              "format=yuv420p"]

    # A hidden alt-ref frame has no picture. No sound: the PDA refuses a clip that has a soundtrack.
    tmp = dst + ".part"
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *cut, "-i", src, "-an",
                    "-vf", ",".join(chain), "-c:v", "libvpx", "-b:v", args.rate, "-crf", "12",
                    "-quality", "good", "-cpu-used", "1", "-auto-alt-ref", "0", "-lag-in-frames", "0",
                    "-f", "ivf", tmp], check=True)

    with open(tmp, "rb") as f:
        head = f.read(32)

    # The header the engine asks for (movieplayer.cpp, OpenMovie).
    if head[:12] != b"DKIF\0\0 \0VP80":
        sys.exit("%s: not a clip the engine plays" % dst)

    w, h, rate, scale, frames = struct.unpack("<HHIII", head[12:28])
    if frames == 0:
        sys.exit("%s: no frames; check --start and --end" % src)

    os.replace(tmp, dst)

    stem = os.path.splitext(dst)[0]
    for ext in (".ogg", ".flac", ".mp3", ".opus", ".wav"):
        if os.path.exists(stem + ext):
            print("  WARNING: the PDA will not play it beside " + os.path.basename(stem + ext))

    print("%-24s %4dx%-4d %5.1f s %7.1f KB" % (os.path.basename(dst), w, h, frames * scale / rate,
                                               os.path.getsize(dst) / 1024))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("videos", nargs="+")
    ap.add_argument("-o", "--out", default=os.path.join(MOD, "clips"))
    ap.add_argument("--start", type=float)
    ap.add_argument("--end", type=float)
    ap.add_argument("--crop")
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--rate", default="1500k")
    args = ap.parse_args()

    ffmpeg = find_ffmpeg()
    os.makedirs(args.out, exist_ok=True)

    for src in sources(args.videos):
        name = re.sub(r"[^a-z0-9_]+", "_", os.path.splitext(os.path.basename(src))[0].lower()).strip("_")
        convert(ffmpeg, src, os.path.join(args.out, name + ".ivf"), args)


if __name__ == "__main__":
    main()
