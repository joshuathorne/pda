#!/usr/bin/env python3
"""Check that the docs' code samples name things that exist.

WHY THIS EXISTS
---------------
Writing the widget section on 2026-11-16 produced six calls that looked right
and were not: `grid.SetCount`, `grid.First`, `grid.Last` and `view.Load` never
existed, `Meter` was missing an argument, and `DrawView`'s last parameter is a
rotation rather than a zoom. All six were caught by reading the source
afterwards, which is a check a person does once and a script does every time.

Documentation that lies is worse than none: a reader who types what it says
gets a compile error and has to go read the source anyway, having first
decided the docs are untrustworthy.

WHAT IT CHECKS
--------------
Every `PDA_Something.Member(` in a ```zscript block must exist as a declared
member of that class.

It also follows LOCALS, which is where the real mistakes were: a sample that
writes `grid = PDA_Grid.Create()` has told us what `grid` is, so every later
`grid.Member(` in that block is checkable too. Four of the six errors this was
written for were that form. A variable the block never binds is skipped rather
than guessed at.

It also checks the reverse for ARITY, loosely: a documented call must not pass
more arguments than the declaration accepts. Fewer is fine, since trailing
parameters are usually defaulted.
"""
import os
import pathlib
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
ZS = os.path.join(ROOT, "pda_classes")
# Everything a developer reads before typing. The example is checked WHOLE
# rather than for fenced blocks, because it is the one that gets copied.
DOCS = ["DEVELOPING.md", "README.md", "example_service.txt"]


def sources():
    """Every source under pda_classes/, AT ANY DEPTH - see audit_discipline.files
    for why the flat listdir this replaced was a hole rather than a shortcut.
    """
    root = pathlib.Path(ZS)
    out = {}

    for f in sorted(root.rglob("*")):
        if f.suffix in (".txt", ".zs") and f.is_file():
            out[f.relative_to(root).as_posix()] = f.read_text(encoding="utf-8")

    return out


def declarations(src_by_file):
    """class -> {member: max args}, from declarations across every file."""
    decl = {}
    for name, src in src_by_file.items():
        cls = None
        for line in src.split("\n"):
            m = re.match(r"\s*class\s+(PDA_[A-Za-z0-9_]+)", line)
            if m:
                cls = m.group(1)
                decl.setdefault(cls, {})
                continue
            if cls is None:
                continue
            # A member declaration: ... Name( args )  -- or a bare field.
            m = re.match(r"\s+(?:[A-Za-z_][\w<>,\s]*?\s+)?"
                         r"([A-Za-z_]\w*)\s*\((.*)$", line)
            if m and not re.match(r"\s*(if|for|while|return|switch)\b", line):
                args = m.group(2)
                n = 0 if args.strip() in ("", ")") else args.count(",") + 1
                # A wrapped parameter list keeps counting on the next lines;
                # treat an unclosed one as "at least this many" and let the
                # over-count check stay lenient.
                prev = decl[cls].get(m.group(1), 0)
                decl[cls][m.group(1)] = max(prev, n if ")" in args else 99)
            m = re.match(r"\s+(?:static\s+)?[A-Za-z_][\w<>]*\s+"
                         r"([A-Za-z_]\w*)\s*[;=]", line)
            if m:
                decl[cls].setdefault(m.group(1), 0)
    return decl


def main(argv):
    src = sources()
    decl = declarations(src)

    blocks = []

    for name in DOCS:
        p = os.path.join(ROOT, name)

        if not os.path.exists(p):
            print("FAIL: %s is missing, and the docs point readers at it"
                  % name)
            return 1

        doc = open(p, encoding="utf-8").read()

        # example_service.txt is ZScript throughout rather than fenced, and it
        # is the one a developer copies wholesale - so it is checked whole.
        if name.endswith(".txt"):
            blocks.append(doc)
        else:
            blocks += re.findall(r"```zscript\n(.*?)```", doc, re.S)

    if not blocks:
        print("FAIL: no zscript samples found in %s" % ", ".join(DOCS))
        return 1

    bad = []
    checked = 0

    for b in blocks:
        b = re.sub(r"//[^\n]*", "", b)

        # What the block itself says its locals are. `grid = PDA_Grid.Create()`
        # has told us what `grid` is; a name the block never binds is skipped
        # rather than guessed at.
        local = {}
        for m in re.finditer(r"\b([a-z]\w*)\s*=\s*(PDA_[A-Za-z0-9_]+)\s*\.", b):
            local[m.group(1)] = m.group(2)
        for m in re.finditer(r"\b(PDA_[A-Za-z0-9_]+)\s+([a-z]\w*)\s*[;=]", b):
            local[m.group(2)] = m.group(1)

        calls = []
        for m in re.finditer(r"\b(PDA_[A-Za-z0-9_]+)\s*\.\s*([A-Za-z_]\w*)"
                             r"\s*\(([^;]*)", b):
            calls.append((m.group(1), m.group(2), m.group(3)))
        for m in re.finditer(r"\b([a-z]\w*)\s*\.\s*([A-Za-z_]\w*)"
                             r"\s*\(([^;]*)", b):
            if m.group(1) in local:
                calls.append((local[m.group(1)], m.group(2), m.group(3)))

        for cls, member, args in calls:
            checked += 1

            if cls not in decl:
                bad.append((cls, member, "no such class in pda_classes/"))
                continue
            if member not in decl[cls]:
                bad.append((cls, member, "%s has no member %s" % (cls, member)))
                continue

            head = args.split(")")[0]
            used = 0 if head.strip() == "" else head.count(",") + 1
            allowed = decl[cls][member]
            if allowed != 99 and used > allowed:
                bad.append((cls, member,
                            "called with %d args, declared with %d"
                            % (used, allowed)))

    if bad:
        print("\nFAIL: the docs carry %d call(s) that do not match the "
              "source.\n" % len(bad))
        for cls, member, why in bad:
            print("   %s.%s  --  %s" % (cls, member, why))
        print("\nRead the declaration and fix the sample. A reader who types "
              "what the\ndocs say should get working code.\n")
        return 1

    print("docs: %d documented PDA_* call(s) across %d sample(s) in %d file(s) "
          "all resolve" % (checked, len(blocks), len(DOCS)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
