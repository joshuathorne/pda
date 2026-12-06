import zipfile, os, sys

src = sys.argv[1]
out = sys.argv[2]

# Source-side only. credits.txt ships: it carries the Font Awesome attribution.
SKIP_DIRS = {'.git', 'tools', '__pycache__'}
SKIP_FILES = {'.gitignore', '.gitattributes'}



# Any .md outside KEEP_DOCS is a working document and stays out of the pk3.
KEEP_DOCS = {'README.md', 'DEVELOPING.md'}


def is_working_doc(name):
    return name.lower().endswith('.md') and name not in KEEP_DOCS

files = []
for root, dirs, fs in os.walk(src):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for f in fs:
        if f in SKIP_FILES or is_working_doc(f):
            continue
        full = os.path.join(root, f)
        rel = os.path.relpath(full, src).replace(os.sep, '/')
        files.append((full, rel))
files.sort(key=lambda t: t[1])

with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for full, rel in files:
        z.write(full, rel)

print("wrote %s" % out)
print("  entries: %d   size: %d bytes" % (len(files), os.path.getsize(out)))
top = {}
for _, rel in files:
    k = rel.split('/')[0] if '/' in rel else rel
    top[k] = top.get(k, 0) + 1
for k in sorted(top):
    print("    %-24s %d" % (k, top[k]))
