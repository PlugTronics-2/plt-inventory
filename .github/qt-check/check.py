"""Runs the Qt app on real Windows with made-up parts: every window, printing to PDF, the update page and a whole update.
Usage: check.py <folder that holds qt> <update zip> <engine address> <pictures folder>"""
import glob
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

ROOT, ZIP, URL, SHOTS = sys.argv[1:5]
APP = os.path.join(ROOT, "qt", "app")
os.makedirs(SHOTS, exist_ok=True)
bad = 0


def ok(name, good, more=""):
    global bad
    bad += not good
    print("ok    " if good else "FAILED", name, "" if good else more, flush=True)


def api(method, path, body=None):
    global cookie
    r = urllib.request.urlopen(urllib.request.Request(URL + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                                      headers={"Cookie": cookie}))
    cookie = (r.headers["Set-Cookie"] or cookie).split(";")[0]
    return json.loads(r.read() or b"null")


cookie = ""
api("POST", "/api/setup", {"password": "windows-check"})
now = int(time.time() * 1000)
for i, (n, c, v, p, q) in enumerate((("RES-10K", "Resistors", "10k ohm 1%", "0805", 120), ("RES-4K7", "Resistors", "4.7k ohm 1%", "0603", 60), ("CAP-100N", "Capacitors", "100nF 50V", "0603", 85),
                                     ("CAP-10U", "Capacitors", "10uF 25V", "0805", 4), ("LOGIC-NAND", "ICs", "2-input NAND", "SOT-23-5", 20), ("REG-3V3", "Voltage regulators", "3.3V LDO", "SOIC-8", 0),
                                     ("LED-RED", "LEDs", "Red LED", "0603", 50), ("USB-C-16", "Connectors", "USB-C socket", "USB-C", 7), ("M3x10", "Screws", "M3 x 10 mm", "M3", 40))):
    use = [{"d": now // 86400000 - d, "o": (d * 7 + i) % 9, "i": 0} for d in range(70, -1, -4)]
    api("PUT", f"/api/parts/demo{i}", {"name": n, "cat": c, "val": v, "pkg": p, "loc": f"BIN-{i % 3 + 1}", "qty": q, "min": 5, "note": "", "thumb": "", "drawn": True,
                                       "hist": [], "use": use, "createdAt": now - 71 * 86400000, "updatedAt": now})
api("PUT", "/api/orders/demo", {"supplier": "Example", "no": "1001", "date": "2027-01-01", "status": "incoming", "createdAt": now, "lines": [{"mpn": "REG-3V3", "qty": 25, "price": .8}]})

os.environ["PLT_URL"] = URL
sys.path.insert(0, APP)
import plt_app as P                                                   # noqa: E402
from PySide6.QtCore import QSettings                                 # noqa: E402
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo            # noqa: E402
from PySide6.QtWidgets import QApplication                           # noqa: E402

ok("the compiled app is what runs", P.__file__.endswith("plt_app.pyc"), P.__file__)
errors = []
sys.excepthook = lambda k, e, tb: (errors.append(e), sys.__excepthook__(k, e, tb))
app = QApplication([]); app.setStyle("Fusion"); app.setStyleSheet(P.QSS); app.setWindowIcon(P.app_icon())
s = QSettings("PlugTronics", "PLT Inventory Qt"); s.clear(); s.setValue("session", cookie.split("=", 1)[1]); s.sync()


def wait(f, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        if f():
            return True
        time.sleep(.01)
    return False


def rest(t=.4):
    wait(lambda: False, t)


def shot(name, w, screen=False):
    w.raise_(); w.activateWindow(); rest()
    pm = w.screen().grabWindow(0) if screen else w.grab()
    pm.save(os.path.join(SHOTS, name + ".png"))


print("platform", app.platformName(), "screen", app.primaryScreen().size().toTuple(), "scale", app.devicePixelRatio())
eng = P.Engine(s); win = P.Main(eng, s); win.show(); eng.load(lambda c: eng.listen())
ok("parts are there and live", wait(lambda: len(win.cards) == 9 and "Live" in win.livel.text()), win.livel.text())
win.resize(1000, 700); win.move(0, 0); shot("main", win); shot("screen", win, True)
win.step("demo0", -2); ok("a count change is saved", wait(lambda: api("GET", "/api/parts/demo0")["qty"] == 118))
api("POST", "/api/parts/demo1/adjust", {"delta": 5, "by": "phone"}); ok("a change from another device shows", wait(lambda: win.cards["demo1"].qty.text() == "65"))
f = P.FindDialog(win); f.q.setText("9.4k"); f.show(); shot("find", f); f.close()
for name, make in (("item", lambda: P.ItemDialog(win, "demo0")), ("edit", lambda: P.EditDialog(win, "demo2")), ("orders", lambda: P.OrdersDialog(win)), ("bom", lambda: P.BomDialog(win)),
                   ("import", lambda: P.ImportDialog(win)), ("rename", lambda: P.RenameDialog(win, "loc")), ("icons", lambda: P.IconDialog(win)), ("updates", lambda: P.UpdateDialog(win))):
    w = make(); w.show(); shot(name, w); w.close()
lab = P.LabelDialog(win); lab.show(); wait(lambda: lab.addr.count()); shot("labels", lab)
pdf = lab.pdf_bytes(); ok("labels as PDF", pdf.startswith(b"%PDF") and len(pdf) > 5000, len(pdf))
open(os.path.join(SHOTS, "labels.pdf"), "wb").write(pdf)
names = QPrinterInfo.availablePrinterNames(); print("printers:", names)
p2p = next((n for n in names if "PDF" in n), None)
if p2p:
    d = QPrinter(QPrinterInfo.printerInfo(p2p), QPrinter.HighResolution); d.setFullPage(True); out = os.path.join(SHOTS, "printed.pdf"); d.setOutputFileName(out)
    ok("printing through Windows", lab.paint_all(d) and wait(lambda: os.path.exists(out) and os.path.getsize(out) > 1000, 20))
    print("    printer", d.printerName(), d.resolution(), "dpi, page", d.width() * 25.4 / d.resolution(), "x", d.height() * 25.4 / d.resolution(), "mm")
lab.close()

# the real update page, over https
u, got = win.upd, []
u.check(lambda: got.append(1)); wait(lambda: got, 60)
ok("the update page answers over https", bool(u.checked) and "can't reach" not in u.error, u.error); print("    it said:", u.error or u.app or "nothing newer")

# a whole update: this app pretends to be 0.1 and gets the real zip from a page on this PC
web = tempfile.mkdtemp(); shutil.copy(ZIP, web); name = os.path.basename(ZIP); want = name.rsplit("-", 1)[1][:-4]
json.dump({"version": want, "url": name, "sha256": hashlib.sha256(open(ZIP, "rb").read()).hexdigest(), "notes": ["What is new"]}, open(os.path.join(web, "latest.json"), "w"))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a):
        super().__init__(*a, directory=web)

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet); threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["PLT_QT_UPDATES"] = u.page = f"http://127.0.0.1:{srv.server_port}/latest.json"
P.VERSION = "0.1"; open(os.path.join(APP, "version.txt"), "w").write("0.1"); open(os.path.join(APP, "bom.py"), "w").write("raise RuntimeError('left over')")
got.clear(); u.check(lambda: got.append(1)); wait(lambda: got, 60); ok("the button offers it", win.updb.text() == "Update to " + want, win.updb.text())
shot("offer", win)
ended = []; u.ended.connect(ended.append); quits = []; app.quit = lambda: quits.append(1); P.QApplication.instance = staticmethod(lambda: app)
P.UpdateDialog.exec = lambda d: d.show(); win.updb.click(); ok("the update goes through", wait(lambda: quits or ended, 120) and bool(quits), ended)
ok("the new files are in place", open(os.path.join(APP, "version.txt")).read().strip() == want and not os.path.exists(os.path.join(APP, "bom.py")), os.listdir(APP))
ok("the version before is kept", os.path.exists(os.path.join(APP + ".old", "plt_app.pyc")))
win.hide()
ps = 'Get-CimInstance Win32_Process -Filter "Name like \'python%\'" | Where-Object { $_.CommandLine -match "plt_qt" } | ForEach-Object { "$($_.ProcessId) $((Get-Process -Id $_.ProcessId).MainWindowTitle)" }'


def running():
    return subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip() if os.name == "nt" else "0"


said = ""
for _ in range(20):
    said = running(); rest(1)
    if said and len(said.split()) > 1:
        break
ok("the new version opened its window", bool(said), said); print("    window:", said)
rest(3); app.primaryScreen().grabWindow(0).save(os.path.join(SHOTS, "after-update.png"))
if os.name == "nt":
    subprocess.run(["taskkill", "/F", "/PID", said.split()[0]], capture_output=True)
    q = subprocess.Popen([os.path.join(ROOT, "qt", "python", "pythonw.exe"), "-I", os.path.join(APP, "plt_qt.py")]); rest(8)
    subprocess.run(["taskkill", "/PID", str(q.pid)], capture_output=True)            # asks it to close, as the cross in the corner does
    try:
        code = q.wait(20)
    except subprocess.TimeoutExpired:
        code = "it did not close"; q.kill()
    ok("starts and closes normally", code == 0, code)
crash = os.path.join(os.path.expanduser("~"), "plt-inventory-qt-error.txt")
ok("no errors", not errors and not os.path.exists(crash), (errors, open(crash).read() if os.path.exists(crash) else ""))
print("pictures:", [os.path.basename(x) for x in glob.glob(SHOTS + "/*")], "\n", "FAILED" if bad else "all good", flush=True)
P.leave(int(bad > 0))
