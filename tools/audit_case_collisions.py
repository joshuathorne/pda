#!/usr/bin/env python3
"""Fail on class-level ZScript members (incl. inherited) whose names differ only in case,
and on a local that shadows a parameter of its method.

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

# Type arguments: names, one nesting level (`Array<class<Actor> >`). A looser `<[^>]*>` reads
# `i < a.Size() && n > keep;` as a declaration of `keep`.
GENERIC = r'<\s*[\w\.]+(?:\s*<\s*[\w\.]+\s*>)?(?:\s*,\s*[\w\.]+(?:\s*<\s*[\w\.]+\s*>)?)*\s*>'

# A local declaration `Type name =|;|,` (or `let name =`) at line start, after `{` or `;`, or after `for (`.
LOCAL_RE = re.compile(
    r'(?:^|[{;]|\bfor\s*\()\s*(readonly\s*<[^>]*>|[A-Za-z_][\w\.]*(?:\s*' + GENERIC + r')?)'
    r'\s+([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*(=|;|,)')

# A further name in a declaration's comma list.
NEXT_NAME_RE = re.compile(r'\s*([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*(=|;|,|$)')

KEYWORDS = {
    'return', 'if', 'else', 'for', 'while', 'do', 'switch', 'case', 'break',
    'continue', 'default', 'goto', 'let', 'new', 'super', 'self', 'null',
    'true', 'false', 'enum', 'struct', 'class', 'const', 'states', 'in',
    'out', 'deprecated', 'version', 'sizeof', 'alignof',
}


def strip_comments(text):
    # Block comments keep their newlines so line numbers survive; strings empty so their text cannot match.
    text = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), text,
                  flags=re.S)
    text = re.sub(r'"(?:[^"\\\n]|\\.)*"', '""', text)
    return re.sub(r'//.*', '', text)


def field_list(raw, mm):
    """Every name a field declaration matched by FIELD_RE declares: its first, then each after a comma outside
    brackets and before the `;`."""
    names, parts, buf, depth = [mm.group(1)], [], '', 0
    for ch in raw[mm.end(1):]:
        if ch in '([{<':
            depth += 1
        elif ch in ')]}>':
            depth -= 1
        elif depth == 0 and ch in ',;':
            parts.append(buf)
            buf = ''
            if ch == ';':
                break
            continue
        buf += ch
    for part in parts[1:]:
        m = re.match(r'\s*([A-Za-z_]\w*)', part)
        if m and m.group(1).lower() not in KEYWORDS:
            names.append(m.group(1))
    return names


def param_names(text):
    """Names in a parameter list; `text` starts at its '('."""
    inner = text[text.index('(') + 1:]
    depth, cut = 1, len(inner)
    for i, ch in enumerate(inner):
        depth += {'(': 1, ')': -1}.get(ch, 0)
        if depth == 0:
            cut = i
            break
    names = []
    for part in re.split(r',(?![^<]*>)', inner[:cut]):
        part = re.sub(r'\[[^\]]*\]', '', part.split('=')[0]).strip()
        m = re.search(r'\s([A-Za-z_]\w*)$', part)
        if m:
            names.append(m.group(1))
    return names


def skip_initializer(line, i):
    """Index of the `,` or `;` ending the initializer that starts at i, or len(line)."""
    depth = 0
    while i < len(line):
        ch = line[i]
        if ch in '([{':
            depth += 1
        elif ch in ')]}':
            if depth == 0:
                return len(line)
            depth -= 1
        elif ch in ',;' and depth == 0:
            return i
        i += 1
    return len(line)


def local_names(line):
    """Every name a body line declares as a local, comma lists included."""
    names = []
    for m in LOCAL_RE.finditer(line):
        if m.group(1).lower() in KEYWORDS - {'let'}:
            continue
        names.append(m.group(2))
        end, sep = m.end(), m.group(3)
        while True:
            if sep == '=':
                end = skip_initializer(line, end)
                sep = line[end:end + 1]
                end += 1
            if sep != ',':
                break
            nm = NEXT_NAME_RE.match(line, end)
            if not nm:
                break
            names.append(nm.group(1))
            end, sep = nm.end(), nm.group(2)
    return names


def scan(path, members=None, bases=None, shadows=None):
    """Return (class, kindA, nameA, kindB, nameB) collisions; fill members/bases for the inherited pass.
    `shadows` gets (line, class, method, name) for a local that shadows a parameter (VkDoom codegen.cpp:12741-12749 redefinition checks block locals only; 10786-10808 lookup is block-first)."""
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
    # Method being read: its name, its lowered parameter names, and its header until the list closes.
    method, params, header = None, {}, None

    for lineno, raw in enumerate(src.splitlines(), 1):
        m = CLASS_RE.match(raw)
        if m and depth == 0:
            cls, seen, cls_depth = m.group(1), {}, depth
            in_body = False
            method, params, header = None, {}, None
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

        if header is not None:
            header += ' ' + raw
            if header.count('(') <= header.count(')'):
                params = {n.lower(): n for n in param_names(header)}
                header = None

        if (cls and in_body and line_depth > cls_depth + 1 and not in_parens
                and shadows is not None and params):
            for name in local_names(raw):
                if name.lower() in params:
                    shadows.append((lineno, cls, method, name))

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
                if kind == 'method':
                    method, params = name, {}
                    header = raw[raw.index('(', mm.start(1)):]
                    if header.count('(') <= header.count(')'):
                        params = {n.lower(): n for n in param_names(header)}
                        header = None
                # A field list declares every name in it (`bool titleRead, modTitle;`).
                for name in field_list(raw, mm) if kind == 'field' else [name]:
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
    shadow_hits = []

    for f in files:
        shadows = []
        for c in scan(f, members, bases, shadows):
            hits.append((f, c))
        shadow_hits += [(f, s) for s in shadows]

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

    print('audit_case_collisions - case collisions and parameter shadowing')
    print('=' * 62)
    print(f'  files scanned            {len(files):5d}')

    if not hits and not shadow_hits:
        print('\nOK - no field/method/const name collides by case; no local shadows a parameter.')
        return 0

    if hits:
        print(f'\nFAIL: {len(hits)} collision(s). ZScript is case-insensitive, so '
              'each is\n"Attempt to redefine" at compile time.\n')
        for f, (cls, ka, na, kb, nb) in hits:
            print(f'   {f.name}: class {cls}')
            print(f'      {ka} `{na}`  vs  {kb} `{nb}`')
        print('\nName the METHOD for what it DOES - HeaderText, NavGrid, UnitFor,')
        print('DidShrink - and leave the short noun to the field.')

    if shadow_hits:
        print(f'\nFAIL: {len(shadow_hits)} local(s) shadow a parameter; the compiler accepts '
              'it and\nevery later use of the name in that body reads the local.\n')
        for f, (line, cls, meth, name) in shadow_hits:
            print(f'   {f.name}:{line}: {cls}.{meth} declares local `{name}`')

    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
