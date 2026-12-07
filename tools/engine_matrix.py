#!/usr/bin/env python3
"""Load a mod on every supported engine with -norun and check its compile gate.

Run: python tools/engine_matrix.py [mod dir] [--before ARCHIVE...] [--after ARCHIVE...]
     [--iwad FILE] [--engines NAME...] [--out DIR] [--jobs N]
     python tools/engine_matrix.py [mod dir] --parity [ARCHIVE or DIR...]

Default mod: this one. --before and --after add archives or mod directories to the load.

| Build    | Passes when                                                              |
| plain    | it loads on every engine                                                 |
| marked   | an unknown name inside the gate stops UZDoom 5 only                      |
| ungated  | with the gate removed it fails wherever a gated call is missing          |
| probe    | HasLists() is true on UZDoom 5 only; every list count is above 0         |

--parity compares the native and portable answers on UZDoom 5, with each archive loaded in
turn: every indexed Episode* and Skill* call, and ContainerOf over a sample of lumps.

Exit 1 on a failure. Logs and builds go to --out/<mod name>, which each run empties; each load
gets its own config there. The tool empties only a directory that holds its marker file.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

import audit_enginetier as tier

PORTS = "E:/M.Doom/Source Ports"
CLEAN = 1337            # -norun exit code (d_main.cpp:3571)
NATIVE = "UZDoom 5.0.3"
ENGINES = {
    "GZDoom 4.12.2": "gzdoom.exe",
    "GZDoom 4.13.1": "gzdoom.exe",
    "GZDoom 4.14.0": "gzdoom.exe",
    "GZDoom 4.14.1": "gzdoom.exe",
    "GZDoom 4.14.2": "gzdoom.exe",
    "UZDoom 4.14.3": "uzdoom.exe",
    "VKDoom": "vkdoom.exe",
    "VKDoom - Experimental - 11-27-24": "vkdoom.exe",
    NATIVE: "uzdoom.exe",
}
# Gated calls an engine below UZDoom 5 already has.
HAS = {e: {"GetLumpContainer", "GetContainerName"} for e in ("GZDoom 4.14.2", "UZDoom 4.14.3")}
TIMEOUT = 180
MARK = "ENGINE_TIER_MARK"
OWNED = ".engine_matrix"     # marker file of an output directory
ERRORS = re.compile(r"Script error[^\n]*\n[^\n]*|Execution could not continue[^\n]*|unknown base class[^\n]*|"
                    r"Unable to resolve[^\n]*|Attempt to override[^\n]*|[^\n]*Unexpected JIT error[^\n]*")


def fresh(out, mod):
    """Make `out` an empty output directory, or exit when it is inside `mod` or not this tool's."""
    real, root = (os.path.normcase(os.path.realpath(p)) for p in (out, mod))
    if (real + os.sep).startswith(root + os.sep):
        sys.exit(f"--out: {out} is inside the mod")
    if os.path.isdir(out):
        if os.listdir(out) and not os.path.isfile(os.path.join(out, OWNED)):
            sys.exit(f"--out: {out} holds files this tool did not write")
        shutil.rmtree(out)
    os.makedirs(out)
    open(os.path.join(out, OWNED), "w").close()


def members(mod):
    """[(source path, path in the pk3)] of what pack.py ships."""
    out = []
    for root, dirs, files in os.walk(mod):
        dirs[:] = [d for d in dirs if d not in (".git", "tools", "__pycache__")]
        out += [(os.path.join(root, f), os.path.relpath(os.path.join(root, f), mod).replace(os.sep, "/"))
                for f in files]
    return sorted(out, key=lambda t: t[1])


def build(mod, out, changes):
    """Write a pk3 of `mod` with {pk3 path: new text} in place of those files."""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        for src, rel in members(mod):
            if rel in changes:
                z.writestr(rel, changes[rel])
            else:
                z.write(src, rel)


def archive(path, out):
    """A loadable file for an archive or a mod directory."""
    if not os.path.isdir(path):
        return path
    pk3 = os.path.join(out, "with_" + os.path.basename(os.path.normpath(path)) + ".pk3")
    build(path, pk3, {})
    return pk3


def probe(mod, files, body):
    """Changes that add a handler running `body` once every archive is parsed."""
    info = next(rel for _, rel in members(mod) if rel.lower() in ("mapinfo.txt", "zmapinfo.txt"))
    with open(os.path.join(mod, info), encoding="utf-8") as f:
        mapinfo = f.read()
    zs = "\nclass EMX_Probe : StaticEventHandler\n{\n\toverride void OnRegister()\n\t{\n%s\t}\n}\n" % body
    return {"zscript.txt": files["zscript.txt"] + zs,
            info: mapinfo + '\nGameInfo { AddEventHandlers = "EMX_Probe" }\n'}


def probe_body(prefix, calls):
    """Print HasLists() and each list count."""
    lines = f'\t\tConsole.Printf("EMX native=%d", {prefix}_EngineCaps.HasLists());\n'
    for n in (n for n in calls if n.endswith("Count")):
        lines += f'\t\tConsole.Printf("EMX count {n} %d", {prefix}_EngineCaps.{n}());\n'
    return lines


def parity_body(prefix, calls):
    """Print each difference between the native and portable classes."""
    nat, por = f"{prefix}_CapsNative", f"{prefix}_CapsPortable"
    text = "\t\tint n, m;\n\t\tString a, b;\n"
    for count in (n for n in calls if n.endswith("Count")):
        kind = count[:-len("Count")]
        text += (f"\t\tn = {nat}.{count}(); m = {por}.{count}();\n"
                 f'\t\tConsole.Printf("EMX {count} %d %d", n, m);\n'
                 f"\t\tfor(int i = 0; i < min(n, m); i++)\n\t\t{{\n")
        for name, (_, ret, params, _) in calls.items():
            if not name.startswith(kind) or params != "int i":
                continue
            fmt = {"String": "%s", "int": "%d", "double": "%.4f"}[ret]
            # The engine's SkillName is a Name, in the case it was first seen anywhere.
            differ = "!(a ~== b)" if name == "SkillName" else "a != b"
            text += (f'\t\t\ta = String.Format("{fmt}", {nat}.{name}(i));\n'
                     f'\t\t\tb = String.Format("{fmt}", {por}.{name}(i));\n'
                     f'\t\t\tif({differ}) Console.Printf("EMX DIFF {name} %d [%s] [%s]", i, a, b);\n')
        text += "\t\t}\n"
    if "ContainerOf" in calls:
        text += (f"\t\tn = Wads.GetNumLumps(); m = 0;\n"
                 f"\t\tfor(int i = 0; i < n; i += 1 + n / 4000)\n"
                 f"\t\t\tif(Wads.GetLumpName(i).Length() > 0 && {nat}.ContainerOf(i) != {por}.ContainerOf(i))\n"
                 f'\t\t\t\tif(m++ < 3) Console.Printf("EMX DIFF ContainerOf %s %d %d", Wads.GetLumpFullName(i), '
                 f"{nat}.ContainerOf(i), {por}.ContainerOf(i));\n")
    return text + '\t\tConsole.Printf("EMX end");\n'


def load(engine, files, iwad, out, tag):
    """(exit code, log) of one -norun load."""
    stem = os.path.join(out, re.sub(r"[^\w.-]+", "_", tag))
    if os.path.exists(stem + ".ini"):
        os.remove(stem + ".ini")
    cmd = [f"{PORTS}/{engine}/{ENGINES[engine]}", "-iwad", iwad, "-file", *files, "-norun", "-nosound",
           "-stdout", "-config", stem + ".ini", "-savedir", os.path.join(out, "saves")]
    with open(stem + ".log", "wb") as f:
        p = subprocess.Popen(cmd, stdout=f, stderr=f, stdin=subprocess.DEVNULL)
        try:
            rc = p.wait(TIMEOUT)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            rc = "timeout"
    with open(stem + ".log", encoding="latin1") as f:
        return rc, f.read()


def verdict(build_name, engine, rc, log, gated):
    """Why one load fails its row of the table, or ""; `gated` is the set of calls behind the gate."""
    native = engine == NATIVE
    loads = rc == CLEAN and not ERRORS.search(log)
    why = (ERRORS.search(log) or [f"exit {rc}"])[0].replace("\n", " ")

    if build_name == "marked" and native:
        return "" if rc != CLEAN and MARK in log else f"gate body was skipped ({why})"
    if build_name == "ungated" and not native and gated - HAS.get(engine, set()):
        return "" if not loads and "/caps.txt" in why else f"expected an error in caps.txt ({why})"
    if not loads:
        return why
    if build_name == "probe":
        m = re.search(r"EMX native=(\d)", log)
        if not m:
            return "the probe printed nothing"
        if (m.group(1) == "1") != native:
            return f"HasLists() is {m.group(1)}"
        zero = [n for n, v in re.findall(r"EMX count (\w+) (-?\d+)", log) if int(v) <= 0]
        if zero:
            return f"{', '.join(zero)} is 0"
    return ""


def matrix(mod, args, files, path, prefix, calls):
    src = files[path]
    opened = src.index(tier.GATE_LINE) + len(tier.GATE_LINE) + len("\n\t\t{\n")
    gated = set(tier.MISSING.findall(tier.code(src))) - {tier.GATE_NAME}
    builds = {
        "plain": {},
        "marked": {path: src[:opened] + f"\t\t\tint mark = {MARK};\n" + src[opened:]},
        "ungated": {path: src.replace(tier.GATE_LINE, "if(true)").replace(tier.GATE_CONST, "")},
        "probe": probe(mod, files, probe_body(prefix, calls)),
    }
    for name, changes in builds.items():
        build(mod, f"{args.out}/{name}.pk3", changes)

    jobs = [(b, e) for b in builds for e in args.engines]

    def run(job):
        b, e = job
        rc, log = load(e, [*args.before, f"{args.out}/{b}.pk3", *args.after], args.iwad, args.out, f"{b}__{e}")
        return job, verdict(b, e, rc, log, gated)

    with ThreadPoolExecutor(args.jobs) as ex:
        got = dict(ex.map(run, jobs))

    print(f"{'':34s}" + "".join(f"{b:9s}" for b in builds))
    for e in args.engines:
        print(f"{e:34s}" + "".join(f"{'ok' if not got[b, e] else 'FAIL':9s}" for b in builds))
    for (b, e), why in got.items():
        if why:
            print(f"  {b} on {e}: {why}")
    return sum(1 for w in got.values() if w)


def parity(mod, args, files, path, prefix, calls):
    exts = (".pk3", ".wad", ".pk7", ".ipk3")
    sets = [()]
    for a in args.parity:
        if os.path.isfile(a):
            sets.append((a,))
        for root, _, names in os.walk(a):
            sets += [(os.path.join(root, f),) for f in sorted(names) if f.lower().endswith(exts)]

    pk3 = f"{args.out}/parity.pk3"
    build(mod, pk3, probe(mod, files, parity_body(prefix, calls)))

    def run(job):
        k, extra = job
        return extra, *load(NATIVE, [*args.before, pk3, *extra, *args.after], args.iwad, args.out, f"parity_{k}")

    bad = skipped = same = 0
    with ThreadPoolExecutor(args.jobs) as ex:
        for extra, rc, log in ex.map(run, enumerate(sets)):
            name = os.path.basename(extra[0]) if extra else "no mapset"
            if "EMX end" not in log:
                skipped += 1
                print(f"  not compared  {name}: exit {rc}")
                continue
            diffs = re.findall(r"EMX DIFF [^\n]*", log)
            diffs += [f"{n} native {a} portable {b}" for n, a, b in re.findall(r"EMX (\w+Count) (\d+) (\d+)", log)
                      if a != b]
            bad += bool(diffs)
            same += not diffs
            for d in diffs[:4]:
                print(f"  DIFF  {name}: {d}")
    print(f"parity: {same} match, {bad} differ, {skipped} not compared")
    return bad + (same == 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mod", nargs="?", default=tier.MOD)
    ap.add_argument("--before", nargs="*", default=[])
    ap.add_argument("--after", nargs="*", default=[])
    ap.add_argument("--iwad", default=f"{PORTS}/DOOM2.WAD")
    ap.add_argument("--engines", nargs="*", default=list(ENGINES), choices=list(ENGINES))
    ap.add_argument("--out", default="E:/tmp/engine_matrix")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--parity", nargs="*")
    args = ap.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")

    absent = [e for e in args.engines if not os.path.isfile(f"{PORTS}/{e}/{ENGINES[e]}")]
    if absent:
        sys.exit(f"not installed under {PORTS}: {', '.join(absent)}")

    args.out = os.path.join(args.out, os.path.basename(os.path.abspath(args.mod)))
    fresh(args.out, args.mod)
    args.before = [archive(p, args.out) for p in args.before]
    args.after = [archive(p, args.out) for p in args.after]

    files = tier.scripts(args.mod)
    path, prefix, funcs, _ = tier.caps(files)
    run = matrix if args.parity is None else parity
    fails = run(args.mod, args, files, path, prefix,
                {n: f for n, f in funcs["CapsNative"].items() if not f[0]})

    print(f"{'FAIL' if fails else 'OK'} - {args.mod}: {fails} failure(s). Logs: {args.out}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
