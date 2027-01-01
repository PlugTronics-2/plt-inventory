"""Puts the qt\\python folder together from the official downloads and checks that every file is the one the app ships with.
Usage: assemble.py <downloads folder> <target folder>"""
import hashlib
import os
import sys
import zipfile

src, to = sys.argv[1:3]
here = os.path.dirname(os.path.abspath(__file__))
inside = {}
for f in os.listdir(src):
    if f.endswith((".whl", ".nupkg")):
        z = zipfile.ZipFile(os.path.join(src, f))
        for n in z.namelist():
            inside["Lib/site-packages/" + n if f.endswith(".whl") else n.removeprefix("tools/")] = (z, n)
bad = []
for line in open(os.path.join(here, "runtime.txt"), encoding="utf-8"):
    sha, name = line.rstrip("\n").split("  ", 1)
    z, n = inside.get(name, (None, None))
    raw = z.read(n) if z else b""
    if hashlib.sha256(raw).hexdigest() != sha:
        bad.append(name)
    path = os.path.join(to, *name.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(raw)
print("files that differ from the official ones:", bad or "none")
sys.exit(bool(bad))
