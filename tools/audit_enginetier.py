#!/usr/bin/env python3
"""Fail when UZDoom 5 code escapes its compile gate (CLAUDE.md, Engine requirement).

Run: python tools/audit_enginetier.py [mod dir...]. Default: this mod. Exit 1 on a violation.
     --selftest seeds one violation per rule into a copy in memory; exit 1 if one goes undetected.

The gate file is the engine/caps.txt under the mod; the class prefix comes from its
<PREFIX>_CapsNative class.
"""
import os
import re
import sys

MOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

GATE_NAME = "GetPhysicsTimeStep"
GATE_LINE = f"if((Function<void>)({GATE_NAME}) || true)"
GATE_CONST = f"const {GATE_NAME} = 0;"
GATE_TEST = f"""return Object.FindFunction("Object", '{GATE_NAME}') != null;"""

# Absent from at least one supported engine below UZDoom 5.
MISSING = re.compile(r"\b(?:AllEpisodes|AllSkills|EpisodeInfo|SkillInfo|GetLumpContainer|GetContainerName|GetPhysicsTimeStep|mDisplayScale|mValueFormat|bExplosive|CanInputSliderValue)\b|\.\s*(?:GetChar|Visible)\s*\(", re.I)

# A function of the native class: the gate line, its block (group 1) and one fallback return.
GATED = re.compile(r"^\t(?:private )?(?:clearscope|ui) static \w+ \w+\([^)\n]*\)[ \t]*\n\t\{\n\t\t" + re.escape(GATE_LINE) +
                   r"\n\t\t\{\n((?:\t\t\t[^\n]*\n|\n)+)\t\t\}\n\n\t\treturn [^;\n]+;\n\t\}\n", re.M)

FUNC = re.compile(r"^\t(private )?(?:clearscope|ui) static (\w+) (\w+)\(([^)\n]*)\)[ \t]*", re.M)


def code(src, strings=False):
    """Source with comments, and string bodies unless `strings`, blanked; names and line count kept."""
    def blank(m):
        t = m.group(0)
        if t[0] == "/":
            return "\n" * t.count("\n")
        return t if strings or t[0] == "'" else t[0] + t[0]
    return re.sub(r'"(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\'|//[^\n]*|/\*.*?\*/', blank, src, flags=re.S)


def line_of(src, pos):
    return src.count("\n", 0, pos) + 1


def scripts(mod):
    """{path relative to mod: source} of every file zscript.txt includes, itself first."""
    names = {os.path.relpath(os.path.join(r, f), mod).replace(os.sep, "/").lower():
             os.path.relpath(os.path.join(r, f), mod).replace(os.sep, "/")
             for r, ds, fs in os.walk(mod) for f in fs}
    found, queue = {}, ["zscript.txt"]
    while queue:
        path = queue.pop(0)
        real = names.get(path.lower())
        if real is None:
            sys.exit(f"{mod}: {path} is missing")
        if real in found:
            continue
        with open(os.path.join(mod, real), encoding="utf-8", errors="replace", newline="") as f:
            found[real] = f.read().replace("\r\n", "\n")
        queue += re.findall(r'^\s*#include\s+"([^"]+)"', found[real], re.M | re.I)
    return found


def caps_path(files):
    hits = [p for p in files if p.endswith("engine/caps.txt")]
    if len(hits) != 1:
        sys.exit(f"expected one included engine/caps.txt, found {hits}")
    return hits[0]


def class_span(src, name):
    """(start, end) of a class body between its column-0 braces, or None."""
    m = re.search(rf"^class {name}\n\{{\n(.*?)^\}}", src, re.M | re.S)
    return (m.start(1), m.end(1)) if m else None


def functions(body):
    """{name: (private, return type, parameters, text after the header)} of a class body."""
    ms = list(FUNC.finditer(body))
    return {m.group(3): (bool(m.group(1)), m.group(2), m.group(4),
                         body[m.end():ms[k + 1].start() if k + 1 < len(ms) else len(body)])
            for k, m in enumerate(ms)}


def caps(files):
    """(path, prefix, {class: functions}, {class: span}) of the gate file."""
    path = caps_path(files)
    src = code(files[path])
    m = re.search(r"^class (\w+)_CapsNative$", src, re.M)
    if not m:
        sys.exit(f"{path}: no <PREFIX>_CapsNative class")
    prefix = m.group(1)
    spans = {k: class_span(src, f"{prefix}_{k}") for k in ("CapsNative", "CapsPortable", "EngineCaps")}
    for k, s in spans.items():
        if s is None:
            sys.exit(f"{path}: no class {prefix}_{k}")
    return path, prefix, {k: functions(src[s[0]:s[1]]) for k, s in spans.items()}, spans


def audit(files):
    """List of violations in {path: source}."""
    path, prefix, funcs, spans = caps(files)
    native = f"{prefix}_CapsNative"
    fails = []

    src = code(files[path])
    blocks, at = [], spans["CapsNative"][0]
    declared = src.rindex(native, 0, at)

    # 2. The native class is gated functions alone.
    for m in [*GATED.finditer(src, *spans["CapsNative"]), None]:
        gap = src[at:m.start() if m else spans["CapsNative"][1]]
        if gap.strip():
            pos = at + len(gap) - len(gap.lstrip())
            fails.append(f"{path}:{line_of(src, pos)}: {native} holds `{gap.strip().splitlines()[0]}` "
                         f"outside a function of `{GATE_LINE}`, its block and a return")
        if m:
            blocks.append(m.span(1))
            at = m.end()

    # 1 and 3. Missing identifiers stay in the gated blocks, and the native class in its file.
    for p, text in files.items():
        src = code(text)
        for m in MISSING.finditer(src):
            inside = p == path and any(a <= m.start() < b for a, b in blocks)
            gate = p == path and m.group(0) == GATE_NAME
            if not inside and not gate:
                fails.append(f"{p}:{line_of(src, m.start())}: {m.group(0)} outside a gated block")
        for m in re.finditer(rf"\b{native}\b", src, re.I):
            if p == path and (m.start() == declared or
                              spans["EngineCaps"][0] <= m.start() < spans["EngineCaps"][1] and
                              src[:m.start()].endswith("return HasLists() ? ")):
                continue
            fails.append(f"{p}:{line_of(src, m.start())}: {native} called without HasLists()")

    # 4. The gate name's fallback, and the run-time test of the same name.
    raw = code(files[path], strings=True)
    if len(re.findall(rf"^{re.escape(GATE_CONST)}$", raw, re.M)) != 1:
        fails.append(f"{path}: expected one `{GATE_CONST}`")
    start, end = class_span(raw, f"{prefix}_EngineCaps")
    if f"\tclearscope static bool HasLists()\n\t{{\n\t\t{GATE_TEST}\n\t}}\n" not in raw[start:end]:
        fails.append(f"{path}: HasLists() is not `{GATE_TEST}`")

    # The three classes answer the same public calls, and the wrappers join them by name.
    want, port, caller = ({n: f for n, f in funcs[k].items() if not f[0]}
                          for k in ("CapsNative", "CapsPortable", "EngineCaps"))
    for n in sorted(set(want) | set(port)):
        if n not in want or n not in port or want[n][1:3] != port[n][1:3]:
            fails.append(f"{path}: {native}.{n} and {prefix}_CapsPortable.{n} differ")
            continue
        call = f"{n}({', '.join(p.split()[-1] for p in want[n][2].split(',') if p.strip())})"
        line = f"return HasLists() ? {native}.{call} : {prefix}_CapsPortable.{call};"
        null = r"(?:if\(!f\) return false;\s+)?" if want[n][2] == "Font f" else ""
        if (n not in caller or caller[n][1:3] != want[n][1:3] or
                not re.fullmatch(rf"\s*\{{\s*{null}{re.escape(line)}\s*\}}\s*", caller[n][3])):
            fails.append(f"{path}: {prefix}_EngineCaps.{n} is not `{line}`")
    return fails


def selftest(files):
    """Seed one violation per rule; return the rules that went undetected."""
    path, prefix, _, _ = caps(files)
    src = files[path]
    other = next(p for p in files if p != path and re.search(r"^class ", files[p], re.M))
    first = src.index(GATE_LINE)
    portable = src.index(f"class {prefix}_CapsPortable")

    def swap(old, new):
        assert old in src, old
        return {**files, path: src.replace(old, new, 1)}

    use = "\nclass Seed { clearscope static int N() { return %s; } }\n"
    seeds = {
        "missing identifier in another file": {**files, other: files[other] + use % "AllSkills.Size()"},
        "missing identifier in the portable class":
            swap(f"class {prefix}_CapsPortable\n{{\n",
                 f"class {prefix}_CapsPortable\n{{\n\tclearscope static int N() {{ return AllSkills.Size(); }}\n"),
        "gate line removed": swap(GATE_LINE, "if(true)"),
        "gate without || true": {**files, path: src[:first] + src[first:].replace(" || true", "", 1)},
        "else on the gate": swap("\t\t}\n\n\t\treturn ", "\t\t}\n\t\telse return 1;\n\n\t\treturn "),
        "field in the native class": swap(f"class {prefix}_CapsNative\n{{\n",
                                          f"class {prefix}_CapsNative\n{{\n\tint cached;\n\n"),
        "missing identifier in another case": {**files, other: files[other] + use % "allskills.size()"},
        "native class in another case": {**files, other: files[other] + use % f"{prefix.lower()}_capsnative.EpisodeCount()"},
        "space-indented function in the native class":
            swap(f"class {prefix}_CapsNative\n{{\n",
                 f"class {prefix}_CapsNative\n{{\n    clearscope static int N() {{ return AllSkills.Size(); }}\n\n"),
        "missing identifier after a name that holds a comment mark":
            {**files, other: files[other] + use % "'//' ? 0 : AllSkills.Size()"},
        "missing identifier between names that hold a quote":
            {**files, other: files[other] + use % "'\"' ? AllSkills.Size() : '\"' ? 1 : 0"},
        "native class extended":
            {**files, path: src + f"\nextend class {prefix}_CapsNative\n{{\n\tclearscope static int N() {{ return 1; }}\n}}\n"},
        "native class in a name": {**files, other: files[other] + use % f"new('{prefix}_CapsNative') ? 1 : 0"},
        "native class called elsewhere": {**files, other: files[other] + use % f"{prefix}_CapsNative.EpisodeCount()"},
        "native call without HasLists": swap("return HasLists() ? ", "return true ? "),
        "gate constant missing": swap(GATE_CONST, ""),
        "run-time test changed": swap("FindFunction(\"Object\"", "FindFunction(\"Thinker\""),
        "run-time test commented out": swap(GATE_TEST, f"// {GATE_TEST}\n\t\treturn true;"),
        "run-time test preceded": swap(GATE_TEST, f"if(true) return true;\n\t\t{GATE_TEST}"),
        "gate constant commented out": swap(GATE_CONST, f"/*\n{GATE_CONST}\n*/"),
        "wrapper calls another function": swap("_CapsNative.ContainerOf(lump)", "_CapsNative.OtherOf(lump)"),
        "wrapper returns early": swap("return HasLists() ? ", "if(true) return 0;\n\t\treturn HasLists() ? "),
        "native call behind another class's HasLists":
            swap(f"class {prefix}_CapsPortable\n{{\n",
                 f"class {prefix}_CapsPortable\n{{\n\tprivate clearscope static bool HasLists() {{ return true; }}\n"
                 f"\tprivate clearscope static int N() {{ return HasLists() ? {prefix}_CapsNative.EpisodeCount() : 0; }}\n"),
        "run-time test in another class":
            {**files, path: src.replace(GATE_TEST, "return true;").replace(
                f"class {prefix}_CapsPortable\n{{\n",
                f"class {prefix}_CapsPortable\n{{\n\tclearscope static bool HasLists()\n\t{{\n\t\t{GATE_TEST}\n\t}}\n\n")},
        "portable function missing": {**files, path: src[:portable] + re.sub(
            r"(\tclearscope static \w+ )(\w+)", r"\1Seed\2", src[portable:], count=1)},
    }
    missed = []
    for name, seeded in seeds.items():
        got = audit(seeded)
        print(f"  {'caught' if got else 'MISSED':7s} {name}" + (f": {got[0]}" if got else ""))
        if not got:
            missed.append(name)
    return missed


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    bad = 0
    for mod in args or [MOD]:
        files = scripts(mod)
        fails = audit(files)
        for f in fails:
            print(f"  {f}")
        if "--selftest" in sys.argv and not fails:
            fails = selftest(files)
        bad += len(fails)
        print(f"{'FAIL' if fails else 'OK'} - {mod}: {len(files)} scripts, {len(fails)} engine-tier violation(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
