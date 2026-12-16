"""Upgrade catalog for Death Foretold 2.5 BFG Edition (D4T).

rows(archives) reads the pk3(s) with zipfile and returns one dict per
ownable upgrade:

  weapon  weapon class the upgrade belongs to (D4Shotgun ...), '' for none
  kind    'mod' | 'upgrade' | 'other'
  token   inventory class; the player owns the row when CountInv(token) >= tier
  tier    1, or the count the game itself tests (EMGVpiece is owned at 10)
  name    text the game shows when the upgrade is granted
  active  inventory class present while the mod is the selected one, or ''
  src     "<name path:line> ; <class path:line>"

Sources, all parsed from the archive:
  * Scripts/Weapons.acs  upgradeList[] / moduleEnabler[]   the 32 weapon
    tokens and their active tokens (hand-written list, parsed as such)
  * DECORATE             pickup classes that A_GiveInventory a token and call
    ACS "DisplayModuleAcquired" with an index; weapon classes whose states
    test the token (weapon mapping); A_JumpIfInventory thresholds (tier)
  * Scripts/Messages.acs PickedModArray[index] = "\\cdWeapon: \\cjName X",
    the banner text; X is U (upgrade) or M (module)
  * ACS/REWARDS.o        compiled only; array completionistdata[100][4]
    holds the completionist reward texts; Decorate/Rewards.D4T
    CompletionistNProc gives CompletionistNToken (kind 'other')

Deathmatch twins (classes ending in DM) are ignored.

Run with no arguments to print the table and per-kind counts.
"""

import os
import re
import struct
import sys
import zipfile

DEFAULT_ARCHIVES = [
    r"E:/M.Doom/Mods/D4T - Doom 4 - Death Foretold 2.0/D4Tv2.5BFGEdition.pk3",
]


# ---------------------------------------------------------------- archives

class Archives:
    """Text lumps from one or more pk3s; a later archive overrides an earlier one."""

    def __init__(self, archives):
        self.files = {}       # lower path -> (archive basename, real path, bytes)
        for arc in archives:
            with zipfile.ZipFile(arc) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    self.files[info.filename.lower()] = (
                        os.path.basename(arc), info.filename, z.read(info.filename))

    def raw(self, path):
        hit = self.files.get(path.lower())
        return hit[2] if hit else None

    def text(self, path):
        hit = self.files.get(path.lower())
        if not hit:
            return None
        return hit[2].decode("latin-1").replace("\r\n", "\n").replace("\r", "\n")

    def real(self, path):
        hit = self.files.get(path.lower())
        return hit[1] if hit else path

    def names(self):
        return [v[1] for v in self.files.values()]


def strip_comments(src):
    """Blank out // and /* */ comments, keep strings and every newline."""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            out.append(src[i:j + 1])
            i = j + 1
        elif src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in src[i:j]))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def strip_color(s):
    return re.sub(r"\\c(\[[^\]]*\]|.)", "", s)


# ---------------------------------------------------------------- DECORATE

ACTOR_RE = re.compile(r"(?im)^[ \t]*actor[ \t]+([A-Za-z0-9_.]+)[ \t]*(?::[ \t]*([A-Za-z0-9_.]+))?")


def decorate_files(arcs):
    """Root DECORATE lumps plus their #includes, in load order."""
    order, seen = [], set()

    def visit(path):
        key = path.lower()
        if key in seen or arcs.text(path) is None:
            return
        seen.add(key)
        order.append(arcs.real(path))
        for m in re.finditer(r'(?im)^[ \t]*#include[ \t]+"([^"]+)"', strip_comments(arcs.text(path))):
            visit(m.group(1))

    roots = sorted(n for n in arcs.names()
                   if "/" not in n and n.split(".")[0].upper() == "DECORATE")
    for r in roots:
        visit(r)
    return order


def parse_actors(arcs):
    """lower name -> dict(name, parent, file, line, body, body_line). First definition wins."""
    actors = {}
    for path in decorate_files(arcs):
        text = strip_comments(arcs.text(path))
        for m in ACTOR_RE.finditer(text):
            brace = text.find("{", m.end())
            if brace < 0:
                continue
            depth, j = 0, brace
            while j < len(text):
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                elif text[j] == '"':
                    k = text.find('"', j + 1)
                    j = k if k > 0 else j
                j += 1
            name = m.group(1)
            if name.lower() in actors:
                continue
            actors[name.lower()] = dict(
                name=name, parent=(m.group(2) or ""), file=path,
                line=line_of(text, m.start()), body=text[brace:j + 1],
                body_line=line_of(text, brace))
    return actors


def ancestry(actors, key):
    chain, seen = [], set()
    while key and key not in seen:
        seen.add(key)
        chain.append(key)
        a = actors.get(key)
        key = a["parent"].lower() if a and a["parent"] else ""
        if key and key not in actors:
            chain.append(key)
            break
    return chain


def mentions(body, cls):
    return re.search(r'"%s"' % re.escape(cls), body, re.I) is not None


def sbarinfo_weapon_tokens(arcs, weapon_keys):
    """token lower -> (weapon lower, 'path:line') from `inInventory W || W2 { ... inInventory T ... }`."""
    out = {}
    for n in arcs.names():
        if "/" in n or n.split(".")[0].upper() != "SBARINFO":
            continue
        text = strip_comments(arcs.text(n))
        for m in re.finditer(r"(?i)\binInventory\s+([A-Za-z0-9_ \t|,]+?)\s*\{", text):
            owners = [w.strip().lower() for w in re.split(r"\|\||,", m.group(1))]
            owners = [w for w in owners if w in weapon_keys]
            if not owners:
                continue
            depth, j = 0, m.end() - 1
            while j < len(text):
                depth += {"{": 1, "}": -1}.get(text[j], 0)
                if depth == 0:
                    break
                j += 1
            for t in re.finditer(r"(?i)\binInventory\s+([A-Za-z0-9_]+)", text[m.end():j]):
                out.setdefault(t.group(1).lower(), (owners[0], "%s:%d" % (n, line_of(text, m.end() + t.start()))))
    return out


# ---------------------------------------------------------------- ACS

def acs_array(text, name):
    """String literals of a `str name[..]... = { ... };` initializer, as (value, line)."""
    clean = strip_comments(text)
    m = re.search(r"\bstr\s+%s\s*(\[[^\]]*\]\s*)+=\s*\{" % re.escape(name), clean, re.I)
    if not m:
        return []
    depth, j = 0, m.end() - 1
    while j < len(clean):
        if clean[j] == "{":
            depth += 1
        elif clean[j] == "}":
            depth -= 1
            if depth == 0:
                break
        elif clean[j] == '"':
            k = j + 1
            while clean[k] != '"':
                k += 2 if clean[k] == "\\" else 1
            j = k
        j += 1
    block_start = m.end()
    out = []
    for s in re.finditer(r'"((?:[^"\\]|\\.)*)"', clean[block_start:j]):
        out.append((s.group(1), line_of(clean, block_start + s.start())))
    return out


def acs_object_arrays(blob):
    """Decode an ACSE/ACSe object: {array name: [values]} with string arrays as str."""
    if not blob or blob[:4] != b"ACS\0":
        return {}
    diro = struct.unpack_from("<I", blob, 4)[0]
    if blob[diro - 4:diro] in (b"ACSE", b"ACSe"):
        start, end = struct.unpack_from("<I", blob, diro - 8)[0], diro - 8
    else:
        start, end = diro, len(blob)
    chunks, p = {}, start
    while p + 8 <= end:
        cid = blob[p:p + 4].decode("latin-1")
        size = struct.unpack_from("<I", blob, p + 4)[0]
        chunks.setdefault(cid, []).append(blob[p + 8:p + 8 + size])
        p += 8 + size
    strings = []
    if "STRL" in chunks:
        s = chunks["STRL"][0]
        count = struct.unpack_from("<I", s, 4)[0]
        offs = struct.unpack_from("<%dI" % count, s, 12)
        strings = [s[o:s.index(b"\0", o)].decode("latin-1") for o in offs]
    sizes = {}
    for a in chunks.get("ARAY", []):
        for k in range(0, len(a), 8):
            idx, size = struct.unpack_from("<II", a, k)
            sizes[idx] = size
    names = {}
    for mx in chunks.get("MEXP", []):
        count = struct.unpack_from("<I", mx, 0)[0]
        for k in range(count):
            o = struct.unpack_from("<I", mx, 4 + 4 * k)[0]
            names[k] = mx[o:mx.index(b"\0", o)].decode("latin-1")
    str_arrays = set()
    for a in chunks.get("ASTR", []):
        str_arrays.update(struct.unpack_from("<%dI" % (len(a) // 4), a))
    out = {}
    for ai in chunks.get("AINI", []):
        idx = struct.unpack_from("<I", ai, 0)[0]
        vals = list(struct.unpack_from("<%di" % ((len(ai) - 4) // 4), ai, 4))
        vals += [0] * (sizes.get(idx, len(vals)) - len(vals))
        if idx in str_arrays:
            vals = [strings[v] if 0 <= v < len(strings) else "" for v in vals]
        out[names.get(idx, "array%d" % idx)] = vals
    return out


# ---------------------------------------------------------------- rows

def _weapon_rows(arcs, actors, warn):
    wpath = next((n for n in arcs.names() if n.lower() == "scripts/weapons.acs"), None)
    wtext = arcs.text(wpath)
    tokens = acs_array(wtext, "upgradeList")
    enablers = acs_array(wtext, "moduleEnabler")
    if len(tokens) != len(enablers):
        warn("upgradeList has %d entries, moduleEnabler %d" % (len(tokens), len(enablers)))

    mpath = next(n for n in arcs.names() if n.lower() == "scripts/messages.acs")
    mtext = arcs.text(mpath)
    script = re.search(r'Script\s+"DisplayModuleAcquired"', mtext)
    arr_name = re.search(r"(\w+)\[modtype\]\[0\]", mtext[script.end():]).group(1) if script else "PickedModArray"
    flat = acs_array(mtext, arr_name)
    banner = {i: flat[2 * i] for i in range(len(flat) // 2)}

    # pickup classes: token given, then DisplayModuleAcquired(index) in the same state run
    given_index = {}
    for a in actors.values():
        if a["name"].lower().endswith("dm"):
            continue
        last = None
        for ln, line in enumerate(a["body"].split("\n")):
            if re.match(r"\s*[A-Za-z0-9_.]+:\s*$", line) or re.search(r"\b(stop|fail)\b", line, re.I):
                last = None if re.match(r"\s*[A-Za-z0-9_.]+:\s*$", line) else last
            g = re.findall(r'A_GiveInventory\s*\(\s*"([^"]+)"', line, re.I)
            if g:
                last = g[-1]
            d = re.search(r'"DisplayModuleAcquired"\s*,\s*\d+\s*,\s*(\d+)', line)
            if d and last:
                given_index.setdefault(last.lower(), (int(d.group(1)), a["name"],
                                                      "%s:%d" % (a["file"], a["body_line"] + ln)))
            if re.search(r"\b(stop|fail)\b", line, re.I):
                last = None

    weapons = [a for k, a in actors.items()
               if "weapon" in ancestry(actors, k)[1:] and not k.endswith("dm")]
    hud = sbarinfo_weapon_tokens(arcs, {w["name"].lower() for w in weapons})

    rows = []
    for (tok, tline), (act, _) in zip(tokens, enablers):
        tkey = tok.lower()
        cls = actors.get(tkey)
        active = "" if act.lower() == tkey else act
        if active and active.lower() in actors:
            active = actors[active.lower()]["name"]
        refs = [w for w in weapons
                if mentions(w["body"], tok) or (active and mentions(w["body"], active))]
        on_hud = hud.get(tkey)
        if len(refs) > 1:
            warn("%s: several weapons test it: %s" % (tok, [w["name"] for w in refs]))
        if not refs and on_hud:
            refs = [actors[on_hud[0]]]
            warn("%s: no weapon state tests it (effect lives in ACS); weapon from HUD %s"
                 % (tok, on_hud[1]))
        elif refs and on_hud and on_hud[0] != refs[0]["name"].lower():
            warn("%s: states say %s, HUD %s says %s" % (tok, refs[0]["name"], on_hud[1], on_hud[0]))
        elif not refs:
            warn("%s: no weapon found" % tok)
        weapon = refs[0]["name"] if refs else ""
        tier = 1
        if refs:
            amounts = {int(x) for x in re.findall(
                r'A_JumpIfInventory\s*\(\s*"%s"\s*,\s*(\d+)' % re.escape(tok), refs[0]["body"], re.I)}
            if len(amounts) == 1 and max(amounts) > 1:
                tier = amounts.pop()
            elif len(amounts) > 1:
                warn("%s: weapon tests several amounts %s" % (tok, sorted(amounts)))
        name, kind, name_src = tok, "mod" if active else "upgrade", "%s:%d" % (wpath, tline)
        hit = given_index.get(tkey)
        if hit and hit[0] in banner:
            raw, bline = banner[hit[0]]
            plain = strip_color(raw)
            mark = plain[-2:]
            if mark in (" U", " M"):
                plain = plain[:-2]
                if (mark == " M") != bool(active):
                    warn("%s: banner marks it %s, active token says %s" % (tok, mark.strip(), kind))
            else:
                warn("%s: banner %r has no U/M marker; the game cuts its last 2 letters" % (tok, plain))
            name = plain.split(": ", 1)[1] if ": " in plain else plain
            name_src = "%s:%d" % (mpath, bline)
        else:
            warn("%s: no pickup calls DisplayModuleAcquired for it" % tok)
        class_src = "%s:%d" % (cls["file"], cls["line"]) if cls else "(class not found)"
        rows.append(dict(weapon=weapon, kind=kind, token=cls["name"] if cls else tok, tier=tier,
                         name=name, active=active, src="%s ; %s" % (name_src, class_src)))
    return rows


def _completionist_rows(arcs, actors, warn):
    rows = []
    blob_path = data = None
    for n in arcs.names():
        if n.lower().startswith("acs/") and n.lower().endswith(".o"):
            arrays = acs_object_arrays(arcs.raw(n))
            if "completionistdata" in arrays:
                blob_path, data = n, arrays["completionistdata"]
                break
    if not data:
        warn("completionistdata array not found in compiled ACS")
        return rows
    width = 4
    for k, a in sorted(actors.items()):
        m = re.fullmatch(r"completionist(\d+)proc", k)
        if not m:
            continue
        n = int(m.group(1))
        tok = re.search(r'A_GiveInventory\s*\(\s*"(Completionist%dToken)"' % n, a["body"], re.I)
        if not tok:
            continue  # CompletionistGenericProc children: no token is kept
        tcls = actors.get(tok.group(1).lower())
        text = strip_color(data[(n - 1) * width + 2]).strip() if (n - 1) * width + 2 < len(data) else ""
        sub = strip_color(data[(n - 1) * width + 3]).strip() if (n - 1) * width + 3 < len(data) else ""
        if sub and sub != "all monsters killed, all secrets found":
            text = "%s (%s)" % (text, sub)
        rows.append(dict(
            weapon="", kind="other", token=tcls["name"] if tcls else tok.group(1), tier=1,
            name=text or "(no text)", active="",
            src="%s:completionistdata[%d] ; %s:%d" % (
                blob_path, n - 1, tcls["file"] if tcls else a["file"],
                tcls["line"] if tcls else a["line"])))
    rows.sort(key=lambda r: int(re.search(r"\d+", r["token"]).group()))
    return rows


def rows(archives=None, warnings=None):
    archives = archives or DEFAULT_ARCHIVES
    arcs = Archives(archives)
    actors = parse_actors(arcs)
    warns = warnings if warnings is not None else []
    out = _weapon_rows(arcs, actors, warns.append)
    out += _completionist_rows(arcs, actors, warns.append)
    return out


# ---------------------------------------------------------------- CLI

def print_table(rs, warns):
    cols = ["weapon", "kind", "token", "tier", "active", "name", "src"]
    w = {c: max(len(c), *(len(str(r[c])) for r in rs)) for c in cols[:-1]}
    print("  ".join(c.ljust(w[c]) if c in w else c for c in cols))
    for r in rs:
        print("  ".join(str(r[c]).ljust(w[c]) if c in w else str(r[c]) for c in cols))
    print()
    counts = {}
    for r in rs:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    print("rows:", len(rs), " ".join("%s=%d" % kv for kv in sorted(counts.items())))
    for x in warns:
        print("note:", x)


if __name__ == "__main__":
    ws = []
    print_table(rows(sys.argv[1:] or None, ws), ws)
