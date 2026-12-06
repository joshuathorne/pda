#!/usr/bin/env python3
"""Fail on class-level ZScript members (incl. inherited) whose names differ only in case.

Run: python tools/audit_case_collisions.py [root ...] (default pda_classes/). Exit 1 on a hit.
"""

import re
import sys
from pathlib import Path

CLASS_RE = re.compile(r'^\s*(?:class|struct)\s+([A-Za-z_]\w*)'
                      r'(?:\s*:\s*([A-Za-z_]\w*))?', re.I)

# Return type(s), name, "(".
METHOD_RE = re.compile(
    r'^\s*(?:(?:override|virtual|static|native|private|protected|clearscope'
    r'|ui|play|action|deprecated\([^)]*\)|final|vararg|const)\s+)*'
    r'(?:[A-Za-z_][\w<>,\s\.]*?)\s+([A-Za-z_]\w*)\s*\(', re.I)

FIELD_RE = re.compile(
    r'^\s*(?:(?:private|protected|meta|transient|readonly|native|static'
    r'|clearscope|ui|play|deprecated\([^)]*\))\s+)*'
    r'(?:int|uint|int8|uint8|int16|uint16|double|float|bool|string|name'
    r'|sound|color|textureid|translationid|spriteid|statelabel|state|vector2'
    r'|vector3|Array\s*<[^>]*>|class\s*<[^>]*>|[A-Za-z_]\w*)'
    r'(?:\s*<[^>]*>)?\s+([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*(?:,|;|=)', re.I)

CONST_RE = re.compile(r'^\s*const\s+([A-Za-z_]\w*)\s*=', re.I)

KEYWORDS = {
    'return', 'if', 'else', 'for', 'while', 'do', 'switch', 'case', 'break',
    'continue', 'default', 'goto', 'let', 'new', 'super', 'self', 'null',
    'true', 'false', 'enum', 'struct', 'class', 'const', 'states', 'in',
    'out', 'deprecated', 'version', 'sizeof', 'alignof',
}


def strip_comments(text):
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    return re.sub(r'//.*', '', text)


def scan(path, members=None, bases=None):
    """Return (class, kindA, nameA, kindB, nameB) collisions; fill members/bases for the inherited pass."""
    src = strip_comments(path.read_text(encoding='utf-8', errors='replace'))

    cls = None
    depth = 0
    cls_depth = 0
    # The opening brace sits on the line after the class header.
    in_body = False
    # Open-paren depth across lines.
    paren = 0
    # lowered name -> (kind, original)
    seen = {}
    out = []

    for raw in src.splitlines():
        m = CLASS_RE.match(raw)
        if m and depth == 0:
            cls, seen, cls_depth = m.group(1), {}, depth
            in_body = False
            if members is not None:
                members.setdefault(cls, {})
            if bases is not None and m.group(2):
                bases[cls] = m.group(2)

        opens, closes = raw.count('{'), raw.count('}')

        # Depth entering this line. Only class-level declarations collide; locals are legal.
        line_depth = depth

        # Continuation lines of a wrapped parameter list match FIELD_RE; skip them.
        in_parens = paren > 0
        paren += raw.count('(') - raw.count(')')
        if paren < 0:
            paren = 0

        if cls and in_body and line_depth == cls_depth + 1 and not in_parens:
            for kind, rx in (('const', CONST_RE),
                             ('method', METHOD_RE),
                             ('field', FIELD_RE)):
                mm = rx.match(raw)
                if not mm:
                    continue
                name = mm.group(1)
                if name.lower() in KEYWORDS:
                    continue
                key = name.lower()
                if key in seen:
                    prev_kind, prev = seen[key]
                    # Identical spelling is an overload.
                    if prev != name:
                        out.append((cls, prev_kind, prev, kind, name))
                else:
                    seen[key] = (kind, name)
                    if members is not None:
                        members[cls][key] = (kind, name)
                break

        depth += opens - closes

        if cls is not None:
            if depth > cls_depth:
                in_body = True
            elif in_body:
                cls = None

    return out


def main(argv):
    roots = [Path(a) for a in argv[1:]]
    if not roots:
        roots = [Path(__file__).resolve().parent.parent / 'pda_classes']

    files = []
    for r in roots:
        if r.is_dir():
            for pat in ('*.txt', '*.zs', '*.zsc', '*.zc'):
                files += sorted(r.rglob(pat))
        elif r.is_file():
            files.append(r)

    hits = []
    members, bases = {}, {}

    for f in files:
        for c in scan(f, members, bases):
            hits.append((f, c))

    # Inherited collisions: the compiler reports these against the base class's file.
    for cls in sorted(members):
        walked = set()
        base = bases.get(cls)

        while base and base not in walked:
            walked.add(base)

            for key, (kind, name) in members.get(cls, {}).items():
                if key not in members.get(base, {}):
                    continue

                bkind, bname = members[base][key]
                if bname == name:
                    continue

                hits.append((Path(f'{cls} : {base}'),
                             (cls, f'inherited {bkind}', bname, kind, name)))

            base = bases.get(base)

    print('audit_case_collisions - identifiers differing only in case')
    print('=' * 62)
    print(f'  files scanned            {len(files):5d}')

    if not hits:
        print('\nOK - no field/method/const name collides by case.')
        return 0

    print(f'\nFAIL: {len(hits)} collision(s). ZScript is case-insensitive, so '
          'each is\n"Attempt to redefine" at compile time.\n')
    for f, (cls, ka, na, kb, nb) in hits:
        print(f'   {f.name}: class {cls}')
        print(f'      {ka} `{na}`  vs  {kb} `{nb}`')
    print('\nName the METHOD for what it DOES - HeaderText, NavGrid, UnitFor,')
    print('DidShrink - and leave the short noun to the field.')
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
