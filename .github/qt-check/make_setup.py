"""One setup file: the small starter program with the whole app packed behind it.
Usage: make_setup.py <starter.exe> <folder with the python runtime> <folder with the app> <PLT-Inventory.exe> <engine version> <out file>"""
import io, json, os, sys, zipfile
starter, runtime, app, engine, ev, out = sys.argv[1:7]
files = {"PLT Inventory Qt.exe": starter, "qt/PLT-Inventory.exe": engine}
for top, src in (("qt/python", runtime), ("qt/app", app)):
    for d, subs, names in os.walk(src):
        subs[:] = [s for s in subs if s != "__pycache__"]
        for n in names:
            p = os.path.join(d, n); files[top + "/" + os.path.relpath(p, src).replace(os.sep, "/")] = p
v = open(os.path.join(app, "version.txt")).read().strip()
raw = io.BytesIO()
with zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    def put(n, b):
        i = zipfile.ZipInfo(n, (2027, 1, 1, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED; i.external_attr = 0o755 << 16; z.writestr(i, b, compresslevel=9)
    size = 0
    for n in sorted(files):
        with open(files[n], "rb") as f:
            b = f.read()
        size += len(b); put(n, b)
    put("setup.json", json.dumps({"version": v, "engine": ev, "files": len(files), "size": size}))
with open(starter, "rb") as f:
    head = f.read()
with open(out, "wb") as f:
    f.write(head); f.write(raw.getvalue())
print(f"{out}: version {v}, {len(files)} files, {size / 1e6:.0f} MB, packed {os.path.getsize(out) / 1e6:.1f} MB")
