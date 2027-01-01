"""Updates the real app from version to version as a person does, and counts the windows that stay open.
Usage: chain.py <folder that holds qt/python or ''> <folder with the zips> <engine address> <session cookie> <first> <last>"""
import hashlib
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

ROOT, ZIPS, URL, COOKIE, FIRST, LAST = sys.argv[1:7]
WIN = os.name == "nt"
T = tempfile.mkdtemp(prefix="plt chain "); APP = os.path.join(T, "qt", "app"); WEB = os.path.join(T, "web"); os.makedirs(APP); os.makedirs(WEB)
if WIN:
    shutil.copytree(os.path.join(ROOT, "qt", "python"), os.path.join(T, "qt", "python"))
    site = os.path.join(T, "qt", "python", "Lib", "site-packages"); PY = os.path.join(T, "qt", "python", "pythonw.exe")
    here = os.path.dirname(os.path.abspath(__file__)); shutil.copy(os.path.join(here, "drive.py"), site); open(os.path.join(site, "drive.pth"), "w").write("import drive\n")
else:
    PY = sys.executable
bad = 0


def ok(name, good, more=""):
    global bad
    bad += not good
    print("ok    " if good else "FAILED", name, "" if good else more, flush=True)


def offer(v):
    z = f"PLT-Inventory-Qt-{v}.zip"; shutil.copy(os.path.join(ZIPS, z), WEB)
    with open(os.path.join(WEB, "latest.tmp"), "w") as f:
        json.dump({"version": v, "url": z, "sha256": hashlib.sha256(open(os.path.join(WEB, z), "rb").read()).hexdigest(), "notes": ["What is new"]}, f)
    os.replace(os.path.join(WEB, "latest.tmp"), os.path.join(WEB, "latest.json"))


def alive():
    """The processes that run this copy of the app."""
    if WIN:
        ps = 'Get-CimInstance Win32_Process -Filter "Name=\'pythonw.exe\'" | ForEach-Object { "$($_.ProcessId)|$($_.CommandLine)" }'
        lines = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.splitlines()
        return {int(x.split("|")[0]) for x in lines if "plt chain" in x and "--selftest" not in x}
    return {int(x.split()[0]) for x in subprocess.run(["pgrep", "-af", T], capture_output=True, text=True).stdout.splitlines() if "plt_qt.py" in x and "--selftest" not in x}


def log():
    try:
        return [x.split(" ", 1) for x in open(DRIVE + ".log", encoding="utf-8").read().splitlines()]
    except OSError:
        return []


def opened(v, n=1, seconds=60):
    """The process that shows version v, once it has opened for the n-th time."""
    end = time.time() + seconds
    while time.time() < end:
        got = [int(p) for p, t in log() if t == "open " + v]
        if len(got) >= n:
            return got[n - 1]
        time.sleep(.3)
    print("    the app said:", log()); return 0


def only(pid, seconds=12):
    end = time.time() + seconds
    while time.time() < end:
        if alive() == {pid}:
            return True
        time.sleep(.5)
    return False


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a):
        super().__init__(*a, directory=WEB)

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet); threading.Thread(target=srv.serve_forever, daemon=True).start()
DRIVE = os.path.join(T, "do.json")


def do(**k):
    with open(DRIVE + ".tmp", "w") as f:
        json.dump(k, f)
    os.replace(DRIVE + ".tmp", DRIVE)


env = {**os.environ, "PLT_DRIVE": DRIVE, "PLT_URL": URL, "PLT_QT_UPDATES": f"http://127.0.0.1:{srv.server_port}/latest.json"}
os.environ.update(env)
if not WIN:
    env["XDG_CONFIG_HOME"] = os.environ["XDG_CONFIG_HOME"] = T + "/cfg"; os.makedirs(T + "/cfg")
sys.path[:0] = [os.path.join(ROOT, "qt", "python", "Lib", "site-packages")] if WIN else []
from PySide6.QtCore import QSettings                                 # noqa: E402
s = QSettings("PlugTronics", "PLT Inventory Qt"); s.clear(); s.setValue("session", COOKIE); s.sync()
zipfile.ZipFile(os.path.join(ZIPS, f"PLT-Inventory-Qt-{FIRST}.zip")).extractall(APP)
do()
try:
    subprocess.Popen([PY, "-I", os.path.join(APP, "plt_qt.py")], env=env, cwd=T)
    a = opened(FIRST); ok(f"{FIRST} is open", a and only(a), alive())
    steps = ["2.5", LAST] if FIRST == "2.4" and LAST != "2.5" else [LAST]
    was = FIRST
    for v in steps:
        offer(v); do(**{"do": "update", "from": was}); b = opened(v)
        good = bool(b) and only(b)
        if was in ("2.4", "2.5") and (not WIN or v in ("2.4", "2.5")):
            print("    known fault:", was, "stays open next to", v, "->", not good, sorted(alive()))
        else:
            ok(f"{was} to {v}: one window, the new one", good, (b, alive()))
        was = v
    if was not in ("2.4", "2.5"):
        back = open(os.path.join(T, "qt", "app.old", "version.txt")).read().strip(); n = sum(t == "open " + back for _, t in log())
        mine = opened(was); do(**{"do": "back", "from": was}); c = opened(back, n + 1)
        end = time.time() + 12
        while time.time() < end and mine in alive():
            time.sleep(.5)
        ok(f"{was} back to {back}: {was} closes by itself", bool(c) and mine not in alive() and c in alive(), (mine, c, alive()))
    left = alive(); last = next((p for p, t in reversed(log()) if t.startswith("open ")), "0"); v = next((t[5:] for p, t in reversed(log()) if t.startswith("open ")), "")
    do(**{"do": "close", "from": v}); end = time.time() + 12
    while time.time() < end and int(last) in alive():
        time.sleep(.5)
    ok(f"the X closes {v} after the update", int(last) in left and int(last) not in alive(), (left, alive()))
finally:
    for p in alive():
        subprocess.run(["taskkill", "/F", "/PID", str(p)] if WIN else ["kill", "-9", str(p)], capture_output=True)
crash = os.path.join(os.path.expanduser("~"), "plt-inventory-qt-error.txt")
ok("no error file", not os.path.exists(crash), open(crash).read() if os.path.exists(crash) else "")
for p, t in log():
    print("   ", p, t)
print("FAILED" if bad else "all good"); sys.stdout.flush()
sys.exit(bad > 0)
