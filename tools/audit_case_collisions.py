#!/usr/bin/env python3
"""Flag ZScript identifiers inside one class that differ only in CASE.

WHY THIS EXISTS
---------------
ZScript identifiers are case-insensitive, so a FIELD and a METHOD whose names
differ only in case are a hard "Attempt to redefine 'x'" error. It compiles
nothing and the message names the identifier without saying the two spellings
are the same thing.

PDA-HANDOFF-2026-11-15 already records three of these costing real time
(`context`/`Context()`, `grid`/`Grid()`, `unit`/`Unit()`). Three MORE were hit
in one sitting building the armory widgets - `chainCount`/`ChainCount()`,
`zoom`/`Zoom()`, `overflowed`/`Overflowed()` - which is the point at which a
rule stops being a thing to remember and becomes a thing to check.

It also catches the CONST form, which is easy to miss because it does not look
like a name clash at all: `const GAP` beside a local `double gap`.

WHAT IT DOES NOT DO
-------------------
It is a text scan, not a parser. It tracks brace depth to know which class it
is in, and only class-LEVEL declarations count - function locals and wrapped
parameter lists are legal and gave 11 false positives before that was fixed.

It DOES resolve inheritance across the files it is given, because the first
version did not and promptly missed a real one: `CSH_TabArmory` declared `int
view` while its base `CSH_Tab` already had `PDA_SpriteView view`, which is the
same redefinition error one class away. Pass both trees together to get that
check - a subclass here, a base in pda, is the normal arrangement.

Usage:  python tools/audit_case_collisions.py [root ...]
        (default: the zscript/ directory beside this tool's parent)
"""

import re
import sys
from pathlib import Path

CLASS_RE = re.compile(r'^\s*(?:class|struct)\s+([A-Za-z_]\w*)'
                      r'(?:\s*:\s*([A-Za-z_]\w*))?', re.I)

# A method: a return type (possibly multi-return) then a name then "(".
METHOD_RE = re.compile(
    r'^\s*(?:(?:override|virtual|static|native|private|protected|clearscope'
    r'|ui|play|action|deprecated\([^)]*\)|final|vararg|const)\s+)*'
    r'(?:[A-Za-z_][\w<>,\s\.]*?)\s+([A-Za-z_]\w*)\s*\(', re.I)

# A field or const at class level.
FIELD_RE = re.compile(
    r'^\s*(?:(?:private|protected|meta|transient|readonly|native|static'
    r'|clearscope|ui|play|deprecated\([^)]*\))\s+)*'
    r'(?:int|uint|int8|uint8|int16|uint16|double|float|bool|string|name'
    r'|sound|color|textureid|translationid|spriteid|statelabel|state|vector2'
    r'|vector3|Array\s*<[^>]*>|class\s*<[^>]*>|[A-Za-z_]\w*)'
    r'(?:\s*<[^>]*>)?\s+([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*(?:,|;|=)', re.I)

CONST_RE = re.compile(r'^\s*const\s+([A-Za-z_]\w*)\s*=', re.I)

# Things that look like declarations but are not.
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
    """Yield (class, kindA, nameA, kindB, nameB) collisions.

    `members` and `bases` are filled in for the caller so inherited
    collisions can be checked once every file has been read.
    """
    src = strip_comments(path.read_text(encoding='utf-8', errors='replace'))

    cls = None
    depth = 0
    cls_depth = 0
    # A class is not left until its body has actually been ENTERED. Without
    # this the class is cleared on the very line it is found, because the
    # opening brace is on the next line in this codebase's style - which is
    # how the first version of this tool reported "OK" on a file built to
    # fail.
    in_body = False
    # Open-paren depth, carried across lines. See the parameter-list note.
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

        # Depth ENTERING this line. Only declarations at class level matter:
        # a method and a class-level field collide, but a FUNCTION-LOCAL does
        # not. The first version compared everything in the class and reported
        # 11 collisions across code that compiles clean - locals named `h`
        # beside another method's `H`, and a local `label` beside Label().
        line_depth = depth

        # A wrapped PARAMETER LIST is still at class level and its parameters
        # look exactly like fields - `double Alpha = 1.,` on the second line
        # of a signature. Tracking paren depth across lines is what tells the
        # two apart; without it the vendored SBS library reported two
        # collisions that are just parameters named alpha and Alpha.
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
                    # Same spelling and same kind is an overload or a
                    # re-declaration in another scope; only a DIFFERENT
                    # spelling is the trap.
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
        roots = [Path(__file__).resolve().parent.parent / 'zscript']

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

    # Inherited collisions. A member here against the same spelling-insensitive
    # name anywhere up the chain is the same redefinition error, one class
    # away - and it is the one the compiler reports against a file you did not
    # touch, which is what makes it expensive.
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
