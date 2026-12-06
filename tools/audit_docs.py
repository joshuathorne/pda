#!/usr/bin/env python3
"""Fail when a PDA_*.Member( call in the docs' zscript samples names no declared member or passes too many args.

Run: python tools/audit_docs.py. Exit 1 on a mismatch, 0 otherwise.
"""
import os
import pathlib
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
ZS = os.path.join(ROOT, "pda_classes")
# .md files: ```zscript blocks only. .txt files: checked whole.
DOCS = ["DEVELOPING.md", "README.md", "example_service.txt"]


def sources():
    """Return {relative path: source} for every .txt/.zs under pda_classes/, recursively."""
    root = pathlib.Path(ZS)
    out = {}

    for f in sorted(root.rglob("*")):
        if f.suffix in (".txt", ".zs") and f.is_file():
            out[f.relative_to(root).as_posix()] = f.read_text(encoding="utf-8")

    return out


def declarations(src_by_file):
    """Return class -> {member: max args}; 99 means unbounded."""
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
            # Method: [type] Name(args
            m = re.match(r"\s+(?:[A-Za-z_][\w<>,\s]*?\s+)?"
                         r"([A-Za-z_]\w*)\s*\((.*)$", line)
            if m and not re.match(r"\s*(if|for|while|return|switch)\b", line):
                args = m.group(2)
                n = 0 if args.strip() in ("", ")") else args.count(",") + 1
                # An unclosed (wrapped) parameter list counts as unbounded.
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

        # Locals bound in the block to a PDA_ class; unbound names are skipped.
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
