"""Updates the real app and the real PLT-Inventory.exe with one press, as a person does, counts the windows that stay open,
and then starts the newest version on a PC that never had it.
Usage: chain.py <folder that holds qt/python or ''> <folder with the zips> <folder with the engines> <first app> <last app> <first engine> <last engine>"""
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
import urllib.request
import zipfile

ONLY_NEW = "--new" in sys.argv and bool(sys.argv.remove("--new") or 1)
ROOT, ZIPS, ENGINES, FIRST, LAST, EFIRST, ELAST = sys.argv[1:8]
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




def api(method, path, body=None):
    global COOKIE
    rq = urllib.request.Request(URL + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={"Cookie": COOKIE, "Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(rq, timeout=20) as r:
        COOKIE = (r.headers["Set-Cookie"] or COOKIE).split(";")[0]
        return json.loads(r.read() or b"null")


def up(seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        try:
            return api("GET", "/api/state")
        except OSError:
            time.sleep(.3)
    return {}


# the engine of before, with parts, that will be offered the newest one
COOKIE, URL = "", "http://localhost:18120"; ED = os.path.join(T, "engine"); EXE = os.path.join(ED, "PLT-Inventory.exe"); os.makedirs(ED)
file = f"PLT-Inventory-{ELAST}.exe"; shutil.copy(os.path.join(ENGINES, f"PLT-Inventory-{EFIRST}.exe"), EXE); shutil.copy(os.path.join(ENGINES, file), WEB)
with open(os.path.join(WEB, "engine.json"), "w") as f:
    json.dump({"version": ELAST, "url": file, "sha256": hashlib.sha256(open(os.path.join(WEB, file), "rb").read()).hexdigest(), "notes": "What is new"}, f)
eng = subprocess.Popen([EXE, "--no-open", "--this-pc-only", "--port", "18120"], env={**os.environ, "PLT_UPDATE_INSECURE": "1"}, cwd=ED); up()
api("POST", "/api/setup", {"password": "windows-check"}); api("PUT", "/api/parts/one", {"name": "RES-10K", "cat": "Resistors", "qty": 120, "min": 5, "hist": []})
api("POST", "/api/update", {"action": "source", "url": f"http://127.0.0.1:{srv.server_port}/engine.json"})
env = {**os.environ, "PLT_DRIVE": DRIVE, "PLT_URL": URL, "PLT_QT_UPDATES": f"http://127.0.0.1:{srv.server_port}/latest.json"}
os.environ.update(env)
if not WIN:
    env["XDG_CONFIG_HOME"] = os.environ["XDG_CONFIG_HOME"] = T + "/cfg"; os.makedirs(T + "/cfg")
sys.path[:0] = [os.path.join(ROOT, "qt", "python", "Lib", "site-packages")] if WIN else []
from PySide6.QtCore import QSettings                                 # noqa: E402
s = QSettings("PlugTronics", "PLT Inventory Qt"); s.clear(); s.setValue("session", COOKIE.split("=", 1)[1]); s.sync()
zipfile.ZipFile(os.path.join(ZIPS, f"PLT-Inventory-Qt-{FIRST}.zip")).extractall(APP)
do()


def updates():
    global bad
    subprocess.Popen([PY, "-I", os.path.join(APP, "plt_qt.py")], env=env, cwd=T)
    a = opened(FIRST); ok(f"{FIRST} is open", a and only(a), alive())
    offer(LAST); do(**{"do": "update", "from": FIRST}); b = opened(LAST); ok(f"{FIRST} to {LAST}: one window, the new one", bool(b) and only(b), (b, alive())); was = LAST
    st = up(); ok(f"the same press brought PLT-Inventory.exe {ELAST}", st.get("version") == ELAST or api("GET", "/api/update").get("version") == ELAST, st)
    p = api("GET", "/api/parts")["parts"]; ok("the parts and the sign-in are as they were", list(p) == ["one"] and p["one"]["qty"] == 120, p)
    end = time.time() + 12
    while time.time() < end and not any(t == "gave a name" for _, t in log()):
        time.sleep(.5)
    time.sleep(1); ok("asks for the owner's name once", sum(t == "gave a name" for _, t in log()) == 1 and api("GET", "/api/me")["owner"] == "Bench", log())
    if was:                                          # and back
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
    api("POST", "/api/quit")


def new_pc():
    global T, APP, PY, DRIVE, URL, COOKIE
    # a PC that never had it: the folder from the full zip, with PLT-Inventory.exe in its qt folder
    had = T; T = tempfile.mkdtemp(prefix="plt chain new "); APP = os.path.join(T, "qt", "app"); zipfile.ZipFile(os.path.join(ZIPS, f"PLT-Inventory-Qt-{LAST}.zip")).extractall(APP)
    if WIN:
        shutil.copytree(os.path.join(had, "qt", "python"), os.path.join(T, "qt", "python")); PY = os.path.join(T, "qt", "python", "pythonw.exe")
    shutil.copy(os.path.join(ENGINES, file), os.path.join(T, "qt", "PLT-Inventory.exe")); s.clear(); s.sync(); DRIVE = os.path.join(T, "do.json"); do(); env["PLT_DRIVE"] = DRIVE; del env["PLT_URL"]
    if not WIN:
        env["HOME"] = T + "/home"; os.makedirs(T + "/home/Documents")
    subprocess.Popen([PY, "-I", os.path.join(APP, "plt_qt.py")], env=env, cwd=T); c = opened(LAST, seconds=60); ok("first start on a new PC", bool(c) and only(c), (log(), alive()))
    there = next((t[8:] for _, t in log() if t.startswith("welcome ")), ""); ok("its parts are in the folder that was chosen", bool(there) and os.path.isfile(os.path.join(there, "parts.json")), (there, log()))
    s.sync(); URL, COOKIE = "http://localhost:8090", "plt_session=" + (s.value("session") or ""); m = api("GET", "/api/me"); ok("signed in as the owner", m.get("owner") == "Bench" and m.get("version") == ELAST, m)
    if WIN:
        api("POST", "/api/account", {"action": "startup", "startup": False})
    do(**{"do": "close", "from": LAST}); end = time.time() + 12
    while time.time() < end and c in alive():
        time.sleep(.5)
    ok("and closes", c not in alive()); api("POST", "/api/quit"); time.sleep(1.5)
    do(); subprocess.Popen([PY, "-I", os.path.join(APP, "plt_qt.py")], env=env, cwd=T); c = opened(LAST, 2); ok("the second start goes straight to it, also when it is empty", bool(c) and only(c), (log(), alive()))
    do(**{"do": "close", "from": LAST}); end = time.time() + 12
    while time.time() < end and c in alive():
        time.sleep(.5)
    api("POST", "/api/quit")
    if there and there.endswith("Bench's parts"):
        shutil.rmtree(there, ignore_errors=True)


try:
    if not ONLY_NEW:
        updates()
    new_pc()
finally:
    for p in alive():
        subprocess.run(["taskkill", "/F", "/PID", str(p)] if WIN else ["kill", "-9", str(p)], capture_output=True)
    eng.kill()
crash = os.path.join(os.path.expanduser("~"), "plt-inventory-qt-error.txt")
ok("no error file", not os.path.exists(crash), open(crash).read() if os.path.exists(crash) else "")
for p, t in log():
    print("   ", p, t)
print("FAILED" if bad else "all good"); sys.stdout.flush()
sys.exit(bad > 0)
