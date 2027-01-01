"""Runs the real setup file on a real Windows, the way a person does, with made-up parts. Usage: setup_check.py <PLT-Inventory-Setup.exe> <folder for pictures>"""
import base64
import ctypes
import glob
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import winreg

import psutil
import pythoncom
import win32con
import win32gui
import win32process
from PIL import Image, ImageGrab
from win32com.propsys import propsys, pscon
from win32com.shell import shell, shellcon

PICS = sys.argv[2]; SETUP = os.path.join(os.path.expanduser("~"), "Downloads", "PLT-Inventory-Setup.exe")
os.makedirs(os.path.dirname(SETUP), exist_ok=True); shutil.copyfile(sys.argv[1], SETUP)                    # where a person has it
ctypes.windll.user32.SetProcessDPIAware(); os.makedirs(PICS, exist_ok=True)
T = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "PLT Inventory")
DESK, MENU = (os.path.join(shell.SHGetFolderPath(0, k, None, 0), "PLT Inventory.lnk") for k in (shellcon.CSIDL_DESKTOPDIRECTORY, shellcon.CSIDL_PROGRAMS))
UNIN, OURS, RUN = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PLTInventory", r"Software\PlugTronics\PLT Inventory Qt", r"Software\Microsoft\Windows\CurrentVersion\Run"
good = bad = 0


def check(what, ok, more=""):
    global good, bad
    if ok:
        good += 1; print("  ok  ", what, flush=True)
    else:
        bad += 1; print("  FAIL", what, more, flush=True)


def reg(key, name=None):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            if name:
                return winreg.QueryValueEx(k, name)[0]
            return {winreg.EnumValue(k, i)[0]: winreg.EnumValue(k, i)[1] for i in range(winreg.QueryInfoKey(k)[1])}
    except OSError:
        return None


def wait(f, s=30):
    end = time.time() + s
    while time.time() < end:
        x = f()
        if x:
            return x
        time.sleep(.05)
    return f()


def procs(under=T):
    out = []
    for p in psutil.process_iter(["exe"]):
        if (p.info["exe"] or "").lower().startswith(under.lower()):
            out.append(p)
    return out


def windows(title="", cls="", under=""):
    """Windows that can be seen now: [(window, process)]"""
    out = []

    def each(h, _):
        if win32gui.IsWindowVisible(h) and title in win32gui.GetWindowText(h) and cls in win32gui.GetClassName(h) and win32gui.GetWindowText(h):
            pid = win32process.GetWindowThreadProcessId(h)[1]
            try:
                if psutil.Process(pid).exe().lower().startswith(under.lower()):
                    out.append((h, pid))
            except psutil.Error:
                pass
        return True
    win32gui.EnumWindows(each, None)
    return out


def qt(under, title="PLT Inventory"):
    w = [x for x in windows(title, "Qt", under)]
    return w[0][0] if w else 0


def pic(h, name):
    if not win32gui.IsWindow(h):
        return
    l, t, r, b = win32gui.GetWindowRect(h); im = ImageGrab.grab((l, t, r, b), all_screens=True).convert("RGB"); im.save(f"{PICS}/{name}.png")
    if im.width > 900:
        im = im.resize((900, im.height * 900 // im.width), Image.LANCZOS)
    f = io.BytesIO(); im.save(f, "JPEG", quality=90); s = base64.b64encode(f.getvalue()).decode()
    for i in range(0, len(s), 4000):
        print(f"PIC {name} {s[i:i + 4000]}")
    sys.stdout.flush()


def press(h, x, y):
    """A real click of the mouse on this place of the window (in points, from its left top corner without the title)."""
    k = ctypes.windll.user32.GetDpiForWindow(h) / 96; x, y = win32gui.ClientToScreen(h, (round(x * k), round(y * k)))
    ctypes.windll.user32.SetCursorPos(x, y); time.sleep(.15); ctypes.windll.user32.mouse_event(2, 0, 0, 0, 0); time.sleep(.08); ctypes.windll.user32.mouse_event(4, 0, 0, 0, 0); time.sleep(.1)


def leftovers():
    return glob.glob(os.path.join(tempfile.gettempdir(), "PLT Inventory setup *"))


def quiet(*more):
    a = time.time(); n = subprocess.run([SETUP, "--quiet", *more], timeout=180).returncode
    if n:
        log = os.path.join(tempfile.gettempdir(), "plt-inventory-setup.log"); print(open(log, encoding="utf-8").read() if os.path.exists(log) else "no log")
    return n, time.time() - a


def link(f):
    s = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink); s.QueryInterface(pythoncom.IID_IPersistFile).Load(f)
    return s.GetPath(0)[0], s.GetWorkingDirectory(), s.GetIconLocation()[0], s.QueryInterface(propsys.IID_IPropertyStore).GetValue(pscon.PKEY_AppUserModel_ID).GetValue()


def stop():
    for p in procs():
        try:
            p.kill(); p.wait(10)
        except psutil.Error:
            pass


def tree(d):
    return {os.path.relpath(os.path.join(a, f), d): open(os.path.join(a, f), "rb").read() for a, _, c in os.walk(d) for f in c}


def uninstall(q):
    c = reg(UNIN, "UninstallString") + (" --quiet" if q else ""); subprocess.Popen(c)


def forget():
    """A PC where the app has never been: no settings, and no PLT-Inventory.exe that runs."""
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() in ("plt-inventory.exe", "pythonw.exe"):
            p.kill(); p.wait(10)
    for key in (OURS, RUN):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            for n in list(reg(key)):
                if key == OURS or n == "PLTInventory":
                    winreg.DeleteValue(k, n)


forget()
print("== a new PC, with the real windows")
a = time.time(); setup = subprocess.Popen([SETUP])
h = wait(lambda: windows(cls="PLTInventorySetup"), 20); check("the small window is there at once", h and time.time() - a < 4, round(time.time() - a, 1)); time.sleep(.25)
if h:
    pic(h[0][0], "1-getting-ready")
w = wait(lambda: qt(tempfile.gettempdir(), "PLT Inventory setup"), 60); print(f"   the install window after {time.time() - a:.1f} s"); check("the install window opens", w)
check("the small window goes", wait(lambda: not windows(cls="PLTInventorySetup"), 10)); time.sleep(1.5); pic(w, "2-install"); check("nothing is installed yet", not os.path.exists(T))
a = time.time(); press(w, 230, 483); time.sleep(.6); pic(w, "3-busy"); check("installed", wait(lambda: reg(UNIN), 60)); print(f"   installed after {time.time() - a:.1f} s"); time.sleep(1); pic(w, "4-ready")
E = reg(UNIN) or {}; V = open(T + r"\qt\app\version.txt").read().strip(); print("  ", E)
check("the Windows list of apps", E.get("DisplayVersion") == V and E.get("InstallLocation") == T and E.get("Publisher") == "Plug-Tronics" and E.get("EstimatedSize", 0) > 50000)
for f, t in ((DESK, "desktop"), (MENU, "Start menu")):
    try:
        x = link(f); check(f"icon: {t}", x == (T + r"\PLT Inventory Qt.exe", T, T + r"\PLT Inventory Qt.exe", "PlugTronics.PLTInventory"), x)
    except Exception as e:
        check(f"icon: {t}", False, e)
a = time.time(); press(w, 230, 483); app = wait(lambda: qt(T), 40); print(f"   the app after {time.time() - a:.1f} s"); check("the button opens the installed app", app); time.sleep(2); app = qt(T); check("the app is the window in front", win32gui.GetForegroundWindow() == app, win32gui.GetWindowText(win32gui.GetForegroundWindow())); pic(app, "5-first-start"); check("it asks for a name and a password", win32gui.GetWindowRect(app)[2] - win32gui.GetWindowRect(app)[0] > 600 if app else 0)
check("the setup ends", wait(lambda: setup.poll() is not None, 20) and setup.returncode == 0, setup.poll()); check("nothing stays in the temp folder", wait(lambda: not leftovers(), 15), leftovers())
check("no error file", not os.path.exists(os.path.expanduser("~/plt-inventory-qt-error.txt"))); stop()
os.startfile(DESK); check("the icon opens it too", wait(lambda: qt(T), 40)); time.sleep(3); app = qt(T); b = win32gui.GetWindowRect(app); check("closed without a login: it asks for a name again", b[2] - b[0] > 600, b); pic(app, "5b-second-start")

print("== the setup once more, while the app is open")
os.makedirs(T + r"\qt\data", exist_ok=True); open(T + r"\qt\data\note.txt", "w").write("mine"); open(T + r"\qt\app\old.txt", "w").write("x")
pids = {p.pid for p in procs()}; seen, go = {}, [1]


def follow():
    while go:
        now = {(p.pid, p.info["exe"]) for p in procs()}
        for p in now | set(seen):
            a = seen.setdefault(p, [round(time.time() - t0, 1), 0])
            if p in now:
                a[1] = round(time.time() - t0, 1)
        time.sleep(.05)


t0 = time.time(); th = threading.Thread(target=follow, daemon=True); th.start(); n, s = quiet(); go.clear(); th.join()
for (pid, exe), (a, b) in seen.items():
    print("   ran", pid, os.path.basename(exe), "from", a, "to", b)
for f in glob.glob(T + r"\qt\*.before"):
    try:
        os.remove(f); print("   could be removed now", f)
    except OSError as e:
        print("  ", e)
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if any(m.path.lower().endswith(".before") for m in p.memory_maps()):
                print("   held by", p.info)
        except (psutil.Error, OSError):
            pass
print(f"   {s:.1f} s"); check("installs over it", n == 0 and not os.path.exists(T + r"\qt\app\old.txt")); check("closed the open app first", pids and not any(psutil.pid_exists(p) for p in pids), pids)
check("nothing left beside it", not glob.glob(T + r"\qt\*.before") and not os.path.exists(T + r"\.new"), glob.glob(T + r"\qt\*") + os.listdir(T)); check("other files are still there", os.path.exists(T + r"\qt\data\note.txt"))
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNIN, 0, winreg.KEY_SET_VALUE) as k:
    winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, "1.0")
subprocess.Popen([T + r"\PLT Inventory Qt.exe"]); check("the app keeps the version in the Windows list right", wait(lambda: reg(UNIN, "DisplayVersion") == V, 40)); wait(lambda: qt(T), 20)

print("== take it off, with the real windows")
with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as k:
    winreg.SetValueEx(k, "PLTInventory", 0, winreg.REG_SZ, f'"{T}\\qt\\PLT-Inventory.exe" --no-open')
json.dump({f"p{i}": {"name": f"N-{i}", "qty": i, "hist": []} for i in range(5)}, open(T + r"\qt\data\parts.json", "w")); open(T + r"\qt\data\config.json", "w").write('{"passHash": "x"}')
running = {h for h, _ in windows("PLT Inventory", "Qt", T)}; uninstall(False); w = wait(lambda: next((h for h, _ in windows("PLT Inventory", "Qt", T) if h not in running), 0), 40); time.sleep(1.5); pic(w, "6-remove"); check("the remove window", w)
press(w, 230, 455); h = wait(lambda: windows(cls="PLTInventorySetup"), 30); check("the last window", h); check("the program is gone", wait(lambda: not reg(UNIN), 40)); time.sleep(.5)
if h:
    pic(h[0][0], "7-gone"); press(h[0][0], 230, 505); check("its button closes it", wait(lambda: not windows(cls="PLTInventorySetup"), 10))
check("only the data is left", sorted(tree(T)) == [r"qt\data\config.json", r"qt\data\note.txt", r"qt\data\parts.json"], sorted(tree(T))[:9]); check("icons gone", not os.path.exists(DESK) and not os.path.exists(MENU)); check("no longer starts with Windows", not reg(RUN, "PLTInventory")); check("nothing runs", not procs())
n, s = quiet(); check("put back: the parts are in it again", n == 0 and len(json.load(open(T + r"\qt\data\parts.json"))) == 5); check("starts with Windows again", T in (reg(RUN, "PLTInventory") or ""), reg(RUN))
uninstall(True); check("quiet remove", wait(lambda: not reg(UNIN), 60)); shutil.rmtree(T)

print("== a PC that has an inventory")
forget()
old = os.path.join(os.path.dirname(DESK), "Parts", "PLT-Inventory"); os.makedirs(old + r"\data"); z = tempfile.mkdtemp(); import zipfile; zipfile.ZipFile(SETUP).extract("qt/PLT-Inventory.exe", z); shutil.copyfile(z + r"\qt\PLT-Inventory.exe", old + r"\PLT-Inventory.exe")
json.dump({f"p{i}": {"name": f"N-{i}", "qty": i, "hist": []} for i in range(75)}, open(old + r"\data\parts.json", "w")); open(old + r"\data\config.json", "w").write('{"passHash": "x"}'); was = tree(old)
setup = subprocess.Popen([SETUP]); w = wait(lambda: qt(tempfile.gettempdir(), "PLT Inventory setup"), 60); time.sleep(3); pic(w, "8-found"); press(w, 230, 483); check("installed", wait(lambda: reg(UNIN), 60)); time.sleep(1)
check("the inventory is untouched", tree(old) == was); check("the app points to it", os.path.normcase(os.path.normpath(reg(OURS, "engine") or "")) == os.path.normcase(old + r"\PLT-Inventory.exe"), reg(OURS)); check("no second PLT-Inventory.exe", not os.path.exists(T + r"\qt\PLT-Inventory.exe"))
win32gui.PostMessage(w, win32con.WM_CLOSE, 0, 0); check("the cross closes it", wait(lambda: setup.poll() is not None, 20)); uninstall(True); check("removed", wait(lambda: not reg(UNIN), 60)); check("the inventory is still there", tree(old) == was)

print("== a download that was cut off, and the virus scanner")
cut = os.path.join(z, "PLT-Inventory-Setup (1).exe"); open(cut, "wb").write(open(SETUP, "rb").read()[:-200000]); p = subprocess.Popen([cut]); m = wait(lambda: windows("PLT Inventory", "#32770"), 15); check("says so", m)
if m:
    pic(m[0][0], "9-cut-off"); win32gui.PostMessage(m[0][0], win32con.WM_CLOSE, 0, 0)
d = sorted(glob.glob(r"C:\ProgramData\Microsoft\Windows Defender\Platform\*\MpCmdRun.exe")) or [r"C:\Program Files\Windows Defender\MpCmdRun.exe"]
if os.path.exists(d[-1]):
    subprocess.run([d[-1], "-SignatureUpdate"], capture_output=True, timeout=240)
    r = subprocess.run([d[-1], "-Scan", "-ScanType", "3", "-File", SETUP, "-DisableRemediation"], capture_output=True, text=True, timeout=240); print("  ", r.returncode, r.stdout.strip()[-300:]); check("Windows Defender finds nothing", "found no threats" in r.stdout)
print(good, "ok,", bad, "failed"); sys.exit(bool(bad))
