"""Build a map collection's PDA catalogue and write it into that collection's own pk3.

Run from anywhere:
    python build_catalog.py RECIPE --stage DIR [--pack OUT.pk3] [--archive IN.pk3]

RECIPE is a key of RECIPES. --stage writes every generated entry under DIR at its
path inside the archive; DIR must be new, empty, or a stage this tool made, which it
empties first. --pack copies the archive to OUT and updates those entries
there with 7-Zip, deleting catalogue entries the build no longer makes; install OUT
over the archive by hand while no engine holds it. --archive reads another copy of
the collection (the MAPLIB one) in place of the recipe's.

Entries written: pdacat/<recipe>.txt (the catalogue), pdacat/<recipe>/ (tab icons and
set art), zscript/<recipe>.zs (the Service, from TEMPLATE), and a fenced block in the
archive's ZScript root, CVARINFO and MAPINFO. Text outside a fence is kept byte for byte.

Producer of the NEW GAME handoff "SET=<name>|PICK=<lump>|<lump>;<title>|..."
(TEMPLATE, OpenOf), read by pda/pda_classes/screens/tabnewgame.txt PDA_TabNewGame.Handoff.
"""
import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, "E:/tmp/pylibs")

HERE = os.path.dirname(os.path.abspath(__file__))
CUSTOM = os.path.normpath(os.path.join(HERE, "..", ".."))
MAPLIB = os.path.normpath(os.path.join(CUSTOM, "..", "MAPLIB"))

SEVENZIP = "C:/Program Files/7-Zip/7z.exe"

GENERATOR = "pda/tools/build_catalog.py"
FENCE_OPEN = "// >>> pda_catalog"
FENCE_CLOSE = "// <<< pda_catalog"
STAGE_MARK = ".build_catalog_stage"

# pda/pda_classes/shell/page.txt PDA_Page.CTX_ALL, written as a number so the pk3 needs no PDA.
CTX_ALL = 7

# Per-recipe paths and cvar, % the recipe key; TEMPLATE receives DATA and PLAYCVAR.
DATA = "pdacat/%s.txt"
ART = "pdacat/%s/"
PLAYCVAR = "pdacat_%s_play"

# Tab icon: Font Awesome earth-americas.
ICON_NAME = "pdacat_tab_planet"
ICON_GLYPH = 0xF57D

COMPENDIUM_PK3 = os.path.join(CUSTOM, "Compendium", "Compendium-v1a.pk3")
COMPENDIONIUM = os.path.join(CUSTOM, "compendionium")

# ORDER is this collection's row in pda/DEVELOPING.md "Rail orders in use".
RECIPES = {
    "compendium": {
        "cls": "Compendium",
        "archive": COMPENDIUM_PK3,
        "mapinfo": "MAPINFO.txt",
        "tab": "COMPENDIUM",
        "order": 74,
        "name": "Compendium",
        "note": "Dynamo and Omegamax",
        "lobby": "HUBMAP;THE LOBBY;INTERPI2;Omegamax's courtyard - walk to a gateway",
    },
    "compendionium": {
        "cls": "Compendionium",
        "archive": os.path.join(COMPENDIONIUM, "Compendionium_C.pk3"),
        "mapinfo": "filter/doom.id.doom2/mapinfo.txt",
        "tab": "COMPENDIONIUM",
        "order": 76,
        "name": "The Compendionium",
        "note": "Compendium plus the map library",
        "lobby": "HUBMAP;THE LOBBY;INTERPI2;Compendium's courtyard - the added sets are on the arcs",
        "volumes": "ABCDE",
    },
}


# --------------------------------------------------------------- archive input

class Archive:
    """Read-only view of a pk3 with case-insensitive lookup."""

    def __init__(self, path):
        self.path = path
        self.zf = zipfile.ZipFile(path)
        self.names = {n.lower(): n for n in self.zf.namelist()}

    def name(self, path):
        return self.names.get(path.lower())

    def read(self, path):
        n = self.name(path)
        return self.zf.read(n) if n else None

    def lump_names(self, folder):
        """Upper-cased lump names (base name, no extension) under folder/."""
        pre = folder.lower().rstrip("/") + "/"
        out = set()
        for n in self.names:
            if n.startswith(pre) and not n.endswith("/"):
                out.add(os.path.splitext(n.rsplit("/", 1)[1])[0].upper())
        return out


def wad_lumps(data):
    ident, count, off = struct.unpack("<4sii", data[:12])
    if ident not in (b"PWAD", b"IWAD"):
        raise SystemExit("not a wad")
    out = {}
    for i in range(count):
        pos, size, raw = struct.unpack("<ii8s", data[off + 16 * i:off + 16 * i + 16])
        out[raw.rstrip(b"\0").decode("ascii")] = data[pos:pos + size]
    return out


def acs_strings(scripts, array):
    m = re.search(r"str\s+%s\s*\[[^\]]*\]\s*=\s*\{(.*?)\}" % array, scripts, re.S)
    if not m:
        raise SystemExit("hub SCRIPTS has no %s" % array)
    return re.findall(r'"([^"]*)"', m.group(1))


def udmf_blocks(textmap, kind):
    """Each `kind` block's fields, in file order (UDMF indices are that order)."""
    out = []
    for m in re.finditer(r"\b%s\b\s*(?://[^\n]*)?\s*\{([^}]*)\}" % kind, textmap):
        out.append({k.lower(): v.strip().strip('"')
                    for k, v in re.findall(r"(\w+)\s*=\s*([^;]*);", m.group(1))})
    return out


# ------------------------------------------------------------------ the scrape

def scrape_compendium(arc):
    """Compendium's sets, [(title, art, entry lump, [(lump, title), ...]), ...], and no
    pictures to copy: its art is textures already in the archive.

    The hub's vote ACS lists each gateway set's entry map and title (SCRIPTS
    wadPk3Names/wadFullNames). A gateway is a line running ACS_Execute (80) or
    ACS_ExecuteAlways (226) script 1 with the set's index in arg2, and its picture
    is a *PIC texture on that same line. A numbered map joins a gateway set by lump
    minus its two-digit number, or opens a set at a MAPINFO comment header; any other
    map continues the set before it in MAPINFO, and the hub maps ahead of every set
    belong to none.
    """
    hub = wad_lumps(arc.read("Maps/hubmap.wad"))
    scripts = hub["SCRIPTS"].decode("latin-1")
    textmap = hub["TEXTMAP"].decode("latin-1")

    entries = acs_strings(scripts, "wadPk3Names")
    titles = acs_strings(scripts, "wadFullNames")
    if len(entries) != len(titles):
        raise SystemExit("hub lists %d entries and %d titles" % (len(entries), len(titles)))

    sides = udmf_blocks(textmap, "sidedef")
    art = [""] * len(entries)
    for line in udmf_blocks(textmap, "linedef"):
        if line.get("special") not in ("80", "226") or line.get("arg0") != "1":
            continue
        idx = int(line.get("arg2", "0"))
        for key in ("sidefront", "sideback"):
            if key not in line:
                continue
            side = sides[int(line[key])]
            for tex in ("texturemiddle", "texturetop", "texturebottom"):
                if side.get(tex, "").upper().endswith("PIC"):
                    art[idx] = side[tex].upper()
    if "" in art:
        raise SystemExit("gateway sets with no picture: %s"
                         % [entries[i] for i, a in enumerate(art) if not a])

    sets = [[titles[i], art[i], entries[i], []] for i in range(len(entries))]
    gate = {e[:-2]: s for e, s in zip(entries, sets)}

    textures = arc.lump_names("Textures")
    mapinfo = strip_fence(arc.read("MAPINFO.txt").decode("latin-1"))
    lines = mapinfo.split("\n")
    extra = []
    cur = None
    for i, raw in enumerate(lines):
        m = re.match(r'\s*map\s+(\S+)\s+"([^"]*)"', raw, re.I)
        if not m:
            continue
        lump, title = m.group(1).upper(), m.group(2)
        numbered = re.search(r"\d\d$", lump) is not None
        group = lump[:-2]
        header = next((l.strip() for l in reversed(lines[:i]) if l.strip()), "")

        if numbered and group in gate:
            cur = gate[group]
        elif numbered and header.startswith("//"):
            name = header.lstrip("/").strip()
            pic = next((p for p in (group + "PIC", name.split()[0].upper() + "PIC")
                        if p in textures), "")
            cur = [name, pic, lump, []]
            extra.append(cur)
        elif cur is None:
            continue
        cur[3].append((lump, title))

    return [tuple(s) for s in sets + extra if s[3]], {}


def scrape_compendionium(key, recipe):
    """Volume order, each volume's maps.json in file order; Compendium's entry
    expands into its own sets, cut to the maps the volume ships. Also returns
    {archive path: MAPLIB art/title.png, else art/cover.png} for the set pictures."""
    comp, _ = scrape_compendium(Archive(COMPENDIUM_PK3))
    out = []
    pictures = {}
    for vol in recipe["volumes"]:
        path = os.path.join(COMPENDIONIUM, "Compendionium_%s.maps.json" % vol)
        with open(path, encoding="utf-8") as f:
            by_set = json.load(f)["by_set"]

        for folder, s in by_set.items():
            if folder == "Compendium":
                ship = {m["native"] for m in s["maps"]}
                for title, art, entry, maps in comp:
                    kept = [m for m in maps if m[0] in ship]
                    if kept:
                        out.append((title, art, entry, kept))
                continue

            # MAPLIB folders carry the sanitised title that by_set uses as its key.
            pic = next((p for p in (os.path.join(MAPLIB, folder, "art", n)
                                    for n in ("title.png", "cover.png"))
                        if os.path.isfile(p)), None)
            art = (ART % key) + s["prefix"] + ".png" if pic else ""
            if pic:
                pictures[art] = pic
            maps = [(m["native"], m["name"] or m["native"]) for m in s["maps"]]
            out.append((s["title"], art, maps[0][0], maps))
    return out, pictures


# --------------------------------------------------------------- the outputs

def check_field(text):
    """Catalogue fields travel inside ';' records and the '|' handoff."""
    if re.search(r"[;|\r\n]", text):
        raise SystemExit("field %r holds a separator" % text)
    return text


def catalogue(key, recipe, sets):
    out = [
        "# %s - a PDA catalogue, generated by %s" % (recipe["name"], GENERATOR),
        "# Records are KEY=field;field;field, one per line.",
        "TAB=%s;%d;%d;%s%s.png" % (recipe["tab"], recipe["order"], CTX_ALL, ART % key,
                                  ICON_NAME),
        "NAME=" + check_field(recipe["name"]),
        "NOTE=" + check_field(recipe["note"]),
        "LOBBY=" + recipe["lobby"],
    ]
    for title, art, entry, maps in sets:
        out.append("SET=%s;%s;%s" % (check_field(title), check_field(art), check_field(entry)))
        for lump, name in maps:
            out.append("MAP=%s;%s" % (check_field(lump), check_field(name)))
    return "\n".join(out) + "\n"


def strip_fence(text):
    a = text.find(FENCE_OPEN)
    if a < 0:
        return text
    b = text.index(FENCE_CLOSE, a) + len(FENCE_CLOSE)
    return text[:a] + text[b:]


def fenced(old, body):
    """old with its fence holding body; a new fence is appended. Keeps old's line ending."""
    nl = "\r\n" if "\r\n" in old else "\n"
    block = nl.join([FENCE_OPEN + " - generated by %s, do not hand-edit" % GENERATOR]
                    + body + [FENCE_CLOSE])

    a = old.find(FENCE_OPEN)
    if a >= 0:
        b = old.index(FENCE_CLOSE, a) + len(FENCE_CLOSE)
        return old[:a] + block + old[b:]

    if old and not old.endswith(nl):
        old += nl
    return old + block + nl


def render_icons():
    """{file name: PNG bytes}: the full-colour and retro tab icons."""
    import make_icons

    out = {}
    with tempfile.TemporaryDirectory() as scratch:
        make_icons.pair(ICON_NAME, ICON_GLYPH, scratch)
        for name in os.listdir(scratch):
            with open(os.path.join(scratch, name), "rb") as f:
                out[name] = f.read()
    return out


def clear_stage(stage):
    """Empties a stage this tool made; refuses any other non-empty directory."""
    if not os.path.isdir(stage) or not os.listdir(stage):
        return
    if not os.path.isfile(os.path.join(stage, STAGE_MARK)):
        raise SystemExit("%s is not empty and holds no %s; name a new directory"
                         % (stage, STAGE_MARK))
    shutil.rmtree(stage)


def build(key, archive_path, stage):
    recipe = RECIPES[key]
    arc = Archive(archive_path)
    cls = recipe["cls"]

    sets, pictures = (scrape_compendium(arc) if key == "compendium"
                      else scrape_compendionium(key, recipe))

    files = {}
    files[DATA % key] = catalogue(key, recipe, sets).encode("ascii")
    files["zscript/%s.zs" % key] = (TEMPLATE.replace("@CLS@", cls)
                                    .replace("@DATA@", DATA % key)
                                    .replace("@PLAYCVAR@", PLAYCVAR % key).encode("ascii"))

    for name, data in render_icons().items():
        files[(ART % key) + name] = data
    for dest, src in pictures.items():
        with open(src, "rb") as f:
            files[dest] = f.read()

    def merged(path, body):
        name = arc.name(path)
        if name is None:
            raise SystemExit("%s has no %s" % (archive_path, path))
        files[name] = fenced(arc.read(name).decode("latin-1"), body).encode("latin-1")

    merged("zscript.txt", ['#include "zscript/%s.zs"' % key])
    merged("cvarinfo.txt", [
        "// Plays and seconds per map, LUMP:plays:seconds with '|' between records;",
        "// written by %s_PDACatalog_Play. Renaming it strands every ini's times." % cls,
        'nosave string %s = "";' % (PLAYCVAR % key)])
    merged(recipe["mapinfo"], [
        "GameInfo", "{", '\tAddEventHandlers = "%s_PDACatalog_Play"' % cls, "}"])

    clear_stage(stage)
    os.makedirs(stage, exist_ok=True)
    open(os.path.join(stage, STAGE_MARK), "w").close()
    for path, data in files.items():
        dest = os.path.join(stage, path)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)

    # Entries an earlier build made that this one does not.
    ours = (ART % key, DATA % key, "zscript/%s.zs" % key)
    staged = {p.lower() for p in files}
    stale = [n for low, n in arc.names.items()
             if low.startswith(ours) and low not in staged and not low.endswith("/")]

    print("%s: %d sets, %d maps, %d entries staged in %s, %d stale"
          % (key, len(sets), sum(len(s[3]) for s in sets), len(files), stage, len(stale)))
    return sorted(files), stale


def pack(archive_path, stage, names, stale, out):
    """7-Zip replaces entries in place; Python's zipfile can only add a duplicate."""
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copyfile(archive_path, out)
    if stale:
        subprocess.run([SEVENZIP, "d", "-tzip", out] + stale, check=True,
                       stdout=subprocess.DEVNULL)
    subprocess.run([SEVENZIP, "u", "-tzip", out] + names, cwd=stage, check=True,
                   stdout=subprocess.DEVNULL)

    with zipfile.ZipFile(out) as z:
        for n in names:
            with open(os.path.join(stage, n), "rb") as f:
                if z.read(n) != f.read():
                    raise SystemExit("%s: %s did not land" % (out, n))
        left = {x.lower() for x in z.namelist()} & {s.lower() for s in stale}
        if left:
            raise SystemExit("%s: stale entries remain: %s" % (out, sorted(left)))
    print("packed %s (%d entries updated, %d deleted)" % (out, len(names), len(stale)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("recipe", choices=sorted(RECIPES))
    ap.add_argument("--stage", required=True)
    ap.add_argument("--pack")
    ap.add_argument("--archive")
    a = ap.parse_args()

    archive = a.archive or RECIPES[a.recipe]["archive"]
    names, stale = build(a.recipe, archive, a.stage)
    if a.pack:
        pack(archive, a.stage, names, stale, a.pack)
    return 0


# ------------------------------------------------------------------- TEMPLATE
# @CLS@ is the class prefix; @DATA@ and @PLAYCVAR@ are DATA and PLAYCVAR for the recipe.

TEMPLATE = r'''// Generated by pda/tools/build_catalog.py (TEMPLATE); edit there and rerun.
// PDA destination (pda/DEVELOPING.md "Destinations"); Service is an engine class, so no PDA is required.
class @CLS@_PDACatalog : Service
{
	// A full path: a bare lump name truncates to 8 characters and two collections collide.
	const DATA = "@DATA@";
	const PLAYCVAR = "@PLAYCVAR@";

	// The engine keeps one instance per Service for the session (vmnatives.cpp:72-84),
	// so the catalogue is parsed once, on the first question. Path "" is the top, "s<n>" set n.
	bool loaded;

	String tabDesc;
	String collName;
	String collNote;

	// One entry per top row: lobby rows first, then sets.
	Array<String> topName;
	Array<String> topSub;
	Array<String> topArt;
	Array<String> topOpen;
	Array<String> topBlurb;

	// The slice of the map arrays a set row owns; topFirst is -1 on a lobby row.
	Array<int> topFirst;
	Array<int> topCount;

	Array<String> mapLump;
	Array<String> mapName;

	int liveMaps;

	// The play table as last parsed from playRaw; answers run every frame.
	String playRaw;
	bool playSeen;

	Array<String> pLump;
	Array<int> pPlays;
	Array<int> pSecs;

	override String GetStringUI(String request, String stringArg, int intArg,
		double doubleArg, Object objectArg, Name nameArg)
	{
		Load();

		// switch takes a Name; a String is "Numeric type expected".
		Name r = request;
		String path = stringArg;
		int row = intArg;

		switch (r)
		{
			case 'pda.tab':
				// "" opts out when none of the collection's maps are loaded.
				return liveMaps > 0 ? tabDesc : "";

			case 'pda.head':
				return Head(path);

			case 'pda.row':
				return RowOf(path, row);

			case 'pda.card':
				return CardOf(path, row);

			case 'pda.art':
				return ArtOf(path, row);

			case 'pda.open':
				return OpenOf(path, row);

			case 'pda.layout':
				return SetIndex(path) >= 0 ? "LIST" : "GRID";
		}

		return "";
	}

	override int GetIntUI(String request, String stringArg, int intArg,
		double doubleArg, Object objectArg, Name nameArg)
	{
		Load();

		Name r = request;
		if (r == 'pda.rows') { return Rows(stringArg); }
		return 0;
	}

	int SetIndex(String path) const
	{
		if (path.Length() < 2) { return -1; }
		if (path.Mid(0, 1) != "s") { return -1; }

		int i = path.Mid(1).ToInt();
		if (i < 0 || i >= int(topFirst.Size())) { return -1; }
		return topFirst[i] >= 0 ? i : -1;
	}

	int Rows(String path) const
	{
		int s = SetIndex(path);
		if (s >= 0) { return topCount[s]; }
		return int(topName.Size());
	}

	// Maps the stack cannot reach drop here (LevelInfo.MapExists), and a set left empty goes too.
	void Load()
	{
		if (loaded) { return; }
		loaded = true;

		int lump = Wads.CheckNumForFullName(DATA);
		if (lump < 0) { return; }

		Array<String> lines;
		String all = Wads.ReadLump(lump);
		all.Split(lines, "\n");

		int cur = -1;

		for (int i = 0; i < int(lines.Size()); i++)
		{
			String ln = lines[i];
			ln.Replace("\r", "");

			if (ln.Length() == 0) { continue; }
			if (ln.Mid(0, 1) == "#") { continue; }

			int eq = ln.IndexOf("=");
			if (eq < 0) { continue; }

			Name key = ln.Left(eq);
			String val = ln.Mid(eq + 1);

			Array<String> f;
			val.Split(f, ";");

			switch (key)
			{
				case 'TAB':
					tabDesc = val;
					break;

				case 'NAME':
					collName = val;
					break;

				case 'NOTE':
					collNote = val;
					break;

				case 'LOBBY':
				{
					// lump;label;art;blurb
					if (f.Size() < 2) { break; }
					if (!LevelInfo.MapExists(f[0])) { break; }

					topName.Push(f[1]);
					topSub.Push("WALK IN");
					topArt.Push(f.Size() > 2 ? f[2] : "");
					topOpen.Push("map:" .. f[0]);
					topBlurb.Push(f.Size() > 3 ? f[3] : "");
					topFirst.Push(-1);
					topCount.Push(0);
					liveMaps++;
					break;
				}

				case 'SET':
				{
					// title;art;entrymap
					if (f.Size() < 1) { break; }

					cur = int(topName.Size());

					topName.Push(f[0]);
					topSub.Push("");
					topArt.Push(f.Size() > 1 ? f[1] : "");
					topOpen.Push(String.Format(">s%d", cur));
					topBlurb.Push(f.Size() > 2 ? f[2] : "");
					topFirst.Push(int(mapLump.Size()));
					topCount.Push(0);
					break;
				}

				case 'MAP':
				{
					// lump;title
					if (cur < 0 || f.Size() < 1) { break; }
					if (!LevelInfo.MapExists(f[0])) { break; }

					mapLump.Push(f[0]);
					mapName.Push(f.Size() > 1 ? f[1] : f[0]);
					topCount[cur] = topCount[cur] + 1;
					liveMaps++;
					break;
				}
			}
		}

		// Backwards, so a delete moves no unvisited row; survivors' ">s<n>" are renumbered after.
		for (int i = int(topName.Size()) - 1; i >= 0; i--)
		{
			if (topFirst[i] >= 0 && topCount[i] <= 0)
			{
				topName.Delete(i);
				topSub.Delete(i);
				topArt.Delete(i);
				topOpen.Delete(i);
				topBlurb.Delete(i);
				topFirst.Delete(i);
				topCount.Delete(i);
			}
		}

		for (int i = 0; i < int(topName.Size()); i++)
		{
			if (topFirst[i] >= 0)
			{
				topOpen[i] = String.Format(">s%d", i);
				topSub[i] = String.Format("%d MAPS", topCount[i]);
			}
		}
	}

	String Head(String path)
	{
		PlayRefresh();

		int s = SetIndex(path);

		if (s >= 0)
		{
			int plays, secs, played;
			SetTotals(s, plays, secs, played);

			String head = String.Format("%s  -  %d MAPS", topName[s], topCount[s]);

			if (plays > 0)
			{
				head = head .. String.Format(",  %d PLAYED,  %s", played,
											 Clock(secs));
			}
			return head;
		}

		int sets = 0;
		for (int i = 0; i < int(topFirst.Size()); i++)
		{
			if (topFirst[i] >= 0) { sets++; }
		}

		String head = String.Format("%s  -  %d SETS, %d MAPS",
									collName, sets, int(mapLump.Size()));

		int allSecs = 0, allPlayed = 0;
		for (int i = 0; i < int(pLump.Size()); i++)
		{
			allSecs += pSecs[i];
			allPlayed++;
		}

		if (allPlayed > 0)
		{
			head = head .. String.Format(",  %d PLAYED,  %s", allPlayed,
										 Clock(allSecs));
		}
		else if (collNote.Length() > 0)
		{
			head = head .. "  -  " .. collNote;
		}

		return head;
	}

	// Reparses only when the cvar string has changed.
	void PlayRefresh()
	{
		// nosave drops userinfo (d_main.cpp:1698-1702), so FindCVar's copy is the only one.
		let cv = CVar.FindCVar(PLAYCVAR);
		String raw = cv ? cv.GetString() : "";

		if (raw == playRaw && playSeen) { return; }

		playRaw = raw;
		playSeen = true;

		pLump.Clear();
		pPlays.Clear();
		pSecs.Clear();

		if (raw.Length() == 0) { return; }

		Array<String> recs;
		raw.Split(recs, "|");

		for (int i = 0; i < int(recs.Size()); i++)
		{
			if (recs[i].Length() == 0) { continue; }

			Array<String> f;
			recs[i].Split(f, ":");
			if (f.Size() < 3) { continue; }

			pLump.Push(f[0]);
			pPlays.Push(f[1].ToInt());
			pSecs.Push(f[2].ToInt());
		}
	}

	int PlayRow(String lump) const
	{
		for (int i = 0; i < int(pLump.Size()); i++)
		{
			if (pLump[i] == lump) { return i; }
		}
		return -1;
	}

	void SetTotals(int s, out int plays, out int secs, out int played) const
	{
		plays = 0;
		secs = 0;
		played = 0;

		for (int i = 0; i < topCount[s]; i++)
		{
			int r = PlayRow(mapLump[topFirst[s] + i]);
			if (r < 0) { continue; }

			plays += pPlays[r];
			secs += pSecs[r];
			played++;
		}
	}

	// Hours and minutes; seconds only below a minute.
	String Clock(int secs) const
	{
		if (secs >= 3600)
		{
			return String.Format("%dH %02dM", secs / 3600, (secs % 3600) / 60);
		}
		if (secs >= 60) { return String.Format("%dM", secs / 60); }
		return String.Format("%dS", secs);
	}

	// "CLASS;NAME;SUB;CHAINS"; an empty CLASS draws the row's picture in the cell.
	String RowOf(String path, int row)
	{
		PlayRefresh();

		int s = SetIndex(path);

		if (s >= 0)
		{
			int m = topFirst[s] + row;
			if (row < 0 || row >= topCount[s]) { return ""; }

			// SUB draws against the right margin, so the play figures line up down the list.
			String sub = mapLump[m];

			int r = PlayRow(mapLump[m]);
			if (r >= 0)
			{
				sub = sub .. String.Format("     %dx  %s", pPlays[r],
										   Clock(pSecs[r]));
			}

			return ";" .. mapName[m] .. ";" .. sub;
		}

		if (row < 0 || row >= int(topName.Size())) { return ""; }
		return ";" .. topName[row] .. ";" .. topSub[row];
	}

	String CardOf(String path, int row)
	{
		PlayRefresh();

		int s = SetIndex(path);

		if (s >= 0)
		{
			int m = topFirst[s] + row;
			if (row < 0 || row >= topCount[s]) { return ""; }

			int r = PlayRow(mapLump[m]);
			String played = r >= 0
				? String.Format("PLAYED %d %s  -  %s", pPlays[r],
								pPlays[r] == 1 ? "TIME" : "TIMES", Clock(pSecs[r]))
				: "NEVER PLAYED";

			return mapName[m] .. "|" .. topName[s] .. "  -  " .. mapLump[m]
				.. "|" .. played .. "|ENTER - PLAY";
		}

		if (row < 0 || row >= int(topName.Size())) { return ""; }

		String line = topBlurb[row];

		if (topFirst[row] >= 0)
		{
			int plays, secs, played;
			SetTotals(row, plays, secs, played);

			String stat = played > 0
				? String.Format("%d OF %d PLAYED  -  %s", played,
								topCount[row], Clock(secs))
				: "NEVER PLAYED";

			return topName[row] .. "|" .. topSub[row] .. "|" .. stat
				.. "|ENTER LISTS THEM"
				.. (line.Length() > 0 ? "|FIRST MAP " .. line : "");
		}

		int r = PlayRow(LobbyLump(row));
		String stat = r >= 0
			? String.Format("WALKED IN %d %s  -  %s", pPlays[r],
							pPlays[r] == 1 ? "TIME" : "TIMES", Clock(pSecs[r]))
			: "NEVER OPENED";

		return topName[row] .. "|" .. (line.Length() > 0 ? line : "THE HUB")
			.. "|" .. stat .. "|ENTER WALKS IN";
	}

	// A lobby row's lump lives only in its "map:<lump>" command.
	String LobbyLump(int row) const
	{
		String go = topOpen[row];
		int colon = go.IndexOf(":");
		return colon >= 0 ? go.Mid(colon + 1) : "";
	}

	// Inside a set its picture stays up, naming the set being browsed.
	String ArtOf(String path, int row) const
	{
		int s = SetIndex(path);
		if (s >= 0) { return topArt[s]; }

		if (row < 0 || row >= int(topArt.Size())) { return ""; }
		return topArt[row];
	}

	String OpenOf(String path, int row) const
	{
		int s = SetIndex(path);

		if (s >= 0)
		{
			if (row < 0 || row >= topCount[s]) { return ""; }

			// The whole set goes to NEW GAME with this map picked (PDA_TabNewGame.Handoff); a tab named
			// by string focuses nothing in a stack without it. SET=<name>|PICK=<lump>|<lump>;<title>|...
			String arg = "SET=" .. topName[s]
					  .. "|PICK=" .. mapLump[topFirst[s] + row];

			for (int k = 0; k < topCount[s]; k++)
			{
				int m = topFirst[s] + k;
				arg = arg .. "|" .. mapLump[m] .. ";" .. mapName[m];
			}

			return "tab:PDA_TabNewGame," .. arg;
		}

		if (row < 0 || row >= int(topOpen.Size())) { return ""; }
		return topOpen[row];
	}
}


// Counts entries and seconds per catalogued map into @CLS@_PDACatalog.PLAYCVAR, a nosave cvar:
// CVAR_CONFIG_ONLY (d_main.cpp:1677-1679), archived to the ini, out of savegames and off the network (c_cvars.h:75).
class @CLS@_PDACatalog_Play : StaticEventHandler
{
	const WRITE_EVERY = 10 * TICRATE;

	private String catalogue;
	private bool read;

	private String curLump;
	// Seconds of level.maptime already added; maptime is saved with the level (p_saveg.cpp:976).
	private int banked;

	override void WorldLoaded(WorldEvent e)
	{
		curLump = "";
		banked = 0;

		String lump = level.MapName.MakeUpper();
		if (!Known(lump)) { return; }

		curLump = lump;
		banked = level.maptime / TICRATE;

		// A hub revisit continues the play (events.cpp:1701); a savegame load counts as one.
		if (!e.IsReopen) { Bump(lump, 1, 0); }
	}

	override void WorldTick()
	{
		if (curLump.Length() == 0) { return; }
		if (level.maptime <= 0 || (level.maptime % WRITE_EVERY) != 0) { return; }

		Flush();
	}

	override void WorldUnloaded(WorldEvent e)
	{
		Flush();
		curLump = "";
	}

	// One anchored search of the catalogue text; the Service holds the parsed copy.
	private bool Known(String lump)
	{
		if (!read)
		{
			read = true;

			int n = Wads.CheckNumForFullName(@CLS@_PDACatalog.DATA);
			if (n >= 0) { catalogue = "\n" .. Wads.ReadLump(n); }
		}

		if (catalogue.Length() == 0) { return false; }

		return catalogue.IndexOf("\nMAP=" .. lump .. ";") >= 0
			|| catalogue.IndexOf("\nLOBBY=" .. lump .. ";") >= 0;
	}

	private void Flush()
	{
		if (curLump.Length() == 0) { return; }

		int secs = level.maptime / TICRATE;
		int add = secs - banked;
		if (add <= 0) { return; }

		banked = secs;
		Bump(curLump, 0, add);
	}

	// Rewrites one "LUMP:plays:secs" record of the '|'-separated table.
	private void Bump(String lump, int plays, int secs)
	{
		let cv = CVar.FindCVar(@CLS@_PDACatalog.PLAYCVAR);
		if (!cv) { return; }

		Array<String> recs;
		cv.GetString().Split(recs, "|");

		String rebuilt = "";
		bool found = false;

		for (int i = 0; i < int(recs.Size()); i++)
		{
			if (recs[i].Length() == 0) { continue; }

			Array<String> f;
			recs[i].Split(f, ":");
			if (f.Size() < 3) { continue; }

			String rec = recs[i];

			if (f[0] == lump)
			{
				found = true;
				rec = String.Format("%s:%d:%d", lump, f[1].ToInt() + plays,
									f[2].ToInt() + secs);
			}

			if (rebuilt.Length() > 0) { rebuilt = rebuilt .. "|"; }
			rebuilt = rebuilt .. rec;
		}

		if (!found)
		{
			if (rebuilt.Length() > 0) { rebuilt = rebuilt .. "|"; }
			rebuilt = rebuilt .. String.Format("%s:%d:%d", lump, plays, secs);
		}

		cv.SetString(rebuilt);
	}
}
'''


if __name__ == "__main__":
    sys.exit(main())
