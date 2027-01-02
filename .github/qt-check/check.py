"""Runs the Qt app on real Windows with made-up parts: every window, printing to PDF, the update page a second PC with its
own inventory to be a guest in, and a whole update (chain.py).
Usage: check.py <folder that holds qt> <update zip> <engine address> <address of the second engine> <folder with the engines> <pictures folder>"""
import glob
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT, ZIP, URL, URL2, ENGINES, SHOTS = sys.argv[1:7]
APP = os.path.join(ROOT, "qt", "app")
os.makedirs(SHOTS, exist_ok=True)
bad = 0


def ok(name, good, more=""):
    global bad
    bad += not good
    print("ok    " if good else "FAILED", name, "" if good else more, flush=True)


cookies = {URL: "", URL2: ""}


def api(method, path, body=None, at=URL):
    r = urllib.request.urlopen(urllib.request.Request(at + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                                      headers={"Cookie": cookies[at]}))
    cookies[at] = (r.headers["Set-Cookie"] or cookies[at]).split(";")[0]
    return json.loads(r.read() or b"null")


api("POST", "/api/setup", {"name": "Bench", "password": "windows-check"}); cookie = cookies[URL]
api("POST", "/api/setup", {"name": "Attic", "password": "windows-check"}, URL2)
api("PUT", "/api/parts/far", {"name": "FAR-AWAY", "cat": "Resistors", "qty": 30, "price": 2, "hist": []}, URL2)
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
from PySide6.QtWidgets import QAbstractButton, QApplication, QPushButton  # noqa: E402

ok("the compiled app is what runs", P.__file__.endswith("plt_app.pyc"), P.__file__)
errors = []
sys.excepthook = lambda k, e, tb: (errors.append(e), sys.__excepthook__(k, e, tb))
app = QApplication([]); app.setStyle("Fusion"); app.setStyleSheet(P.QSS); app.setWindowIcon(P.app_icon())
s = QSettings("PlugTronics", "PLT Inventory Qt"); s.clear(); s.setValue("session", cookie.split("=", 1)[1]); s.sync(); P.load_look(s, app)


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
it = P.ItemDialog(win, "demo0", "orders"); it.show(); rest()
ok("part window: six menu lines, a little see-through, shadows", len(it.navs) == 6 and it.navs["orders"].isChecked() and .9 <= it.windowOpacity() < 1 and it.pic.graphicsEffect() is not None, it.windowOpacity())
it.navs["labels"].click(); rest(); ok("part window: the label page", it.stack.currentIndex() == 5 and it.lab.pixmap().width() == 700); shot("item-label", it)
it.navs["stock"].click(); q0 = api("GET", "/api/parts/demo0")["qty"]; it.ins[1].click(); ok("part window: quick put in 5", wait(lambda: api("GET", "/api/parts/demo0")["qty"] == q0 + 5 and it.qty.text() == str(q0 + 5))); it.outs[1].click(); wait(lambda: it.qty.text() == str(q0)); it.close()
P.ItemDialog.last = "stock"
P.S["view"] = "list"; win.relook(); rest(); win.open_item("demo0"); rest()
ok("a part pulls out of the list as a folder", win.pulled == "demo0" and win.folder.isVisible() and not win.cards["demo0"].isVisible() and win.cards["demo1"].graphicsEffect() is not None); shot("folder", win)
win.folder.ins[0].click(); ok("the folder counts", wait(lambda: win.folder.qty.text() == str(q0 + 1))); win.folder.outs[1].click(); wait(lambda: win.folder.qty.text() == str(q0))
win.open_item("demo0"); rest(); ok("and goes back", win.pulled is None and not win.folder.isVisible() and win.cards["demo0"].isVisible() and win.cards["demo1"].graphicsEffect() is None)
P.S["view"] = "cards"; win.relook(); rest(); ok("cards are back", wait(lambda: len(win.cards) == 9 and win.folder is None))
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

# the settings: every page, and every look must reach the window, its title bar and the next start
win.open_settings(); st = win.sets; ok("the settings know this PC", wait(lambda: st.acct))


def press(name):
    b = [x for x in st.findChildren(QAbstractButton) if name in (x.text(), x.accessibleName()) and x.isVisible()]
    ok("there is a " + name, bool(b)); b[0].click(); rest()


def bar():
    """The colour of the title bar as it is on the screen, and the colour it should have."""
    rest(.8); g, f = win.geometry(), win.frameGeometry(); k = win.devicePixelRatio()
    return win.screen().grabWindow(0).toImage().pixelColor(int((f.x() + f.width() * .6) * k), int((f.y() + g.y()) / 2 * k)).name(), P.C["top"]


for key in st.pages:
    st.open(key); shot("set-" + key, win)
for theme in ("Light", "ESD label", "Charcoal teal", "Blueprint", "Gunmetal"):
    st.open("look"); press(theme); a, b = bar(); ok(f"{theme}: the title bar matches", a == b, (a, b)); shot("look-" + theme, win, True)
st.open("list"); press("List"); press("Table"); st.leave(); rest(); ok("a table of parts", P.S["view"] == "table" and len(win.cards) == 9); shot("table", win)
# item IDs (app 3.6, engine 1.14): given by the engine, shown on the line, printed on the label
import re
ok("every part has an item ID", all(re.fullmatch(r"[A-Z]{1,3}-\d{4}", p.get("code") or "") for p in eng.parts.values()) and len({p["code"] for p in eng.parts.values()}) == len(eng.parts), [p.get("code") for p in eng.parts.values()])
ok("the line shows it", all(c.code.text() == eng.parts[i]["code"] for i, c in win.cards.items()))
_im = P.QImage(600, 300, P.QImage.Format_RGB32); _im.fill(0xffffffff); _p = P.QPainter(_im); P.paint_label(_p, 12, 0, 0, (50, 25), next(iter(eng.parts.values())), "", dict(code=True, val=True, pkg=True, bin=True), False); _p.end()
ok("the label prints it", any(_im.pixelColor(x, 40).lightness() < 80 for x in range(20, 300)))
import art
ok("the 3D icons are in", len(art.names()) == 104 and all(k in art.names() for k in art.BY_NAME.values()), len(art.names()))
win.open_settings("list"); press("No tile"); pm = P.drawn({"pkg": "SOIC-8", "cat": "ICs"}, 64).toImage(); ok("an icon with no tile", P.S["tile"] == "none" and pm.pixelColor(32, 2).alpha() == 0 and pm.pixelColor(32, 30).alpha() == 255)
press("Grey tile"); ok("an icon on a grey tile", P.drawn({"pkg": "SOIC-8", "cat": "ICs"}, 64).toImage().pixelColor(32, 2).alpha() == 255); shot("set-list-tile", win)
press("Light tile"); ok("a leadless chip gets its own icon", art.key_for({"pkg": "WFDFPN8 2x3mm", "cat": "ICs"}) == "dfn-8")
ok("an icon on the light tile", P.drawn({"pkg": "0805", "cat": "Resistors"}, 64).toImage().pixelColor(32, 2).name() == art.BG)
win.open_settings("stock"); st.change("defmin", 50); rest(); ok("kept for the next start", json.loads(s.value("prefs"))["view"] == "table" and json.loads(s.value("prefs"))["defmin"] == 50)
if os.name == "nt":
    run = lambda: subprocess.run(["reg", "query", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run"], capture_output=True, text=True).stdout       # noqa: E731
    st.open("start"); had = "PLT" in run(); press("Start with Windows"); on = wait(lambda: "PLT" in run()); rest(1); press("Start with Windows")
    ok("starts with Windows, and not any more", not had and on and wait(lambda: "PLT" not in run()), run())
    import settings
    full = os.path.join(SHOTS, "copy.zip"); ok("a full copy", settings.pack(os.path.join(ROOT, "engine", "data"), full) == 9 and os.path.getsize(full) > 500)
st.open("look"); st.normal(list(P.look.DEF)); rest(); ok("back to normal", P.C["top"] == "#252c31" and P.S["view"] == "cards"); win.close_settings()
# an own logo: taken from a file, kept in the engine, drawn by Windows, and back again (app 3.3, engine 1.12)
win.open_settings("look"); lg = os.path.join(os.environ.get("TEMP", SHOTS), "plt-check-logo.svg"); open(lg, "w").write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 100"><rect x="5" y="5" width="90" height="90" rx="12" fill="#2f9e5b"/><text x="110" y="66" font-family="Segoe UI, Arial" font-size="46" font-weight="700" fill="#ffffff">BENCH</text></svg>')
plain = win.logo.pixmap().toImage(); st.set_logo(lg); ok("an own logo", wait(lambda: P.S["logo"] and win.logo.pixmap().toImage() != plain), [x.text() for x in st.findChildren(P.QLabel, "err")]); rest(); shot("logo", win)
ok("the logo is kept in the engine", urllib.request.urlopen(URL + "/api/logo").read().decode() == P.S["logo"] and len(api("GET", "/api/state")["logo"]) == 12)
st.send_logo(""); ok("back to Plug Tronics", wait(lambda: not P.S["logo"]) and win.logo.pixmap().toImage() == plain); win.close_settings()

# copies in another place (app 3.4, engine 1.13): a folder with a space in its name, the zip, and putting it back
import datetime, shutil, urllib.error, zipfile                       # noqa: E402
usb = os.path.join(os.environ.get("TEMP", SHOTS), "PLT check stick"); shutil.rmtree(usb, ignore_errors=True); os.makedirs(usb)
win.open_settings("backup"); ok("the engine tells about copies", wait(lambda: st.cp and "list" in st.cp), st.cp)
try:
    api("POST", "/api/copies", {"action": "set", "dir": os.path.join(ROOT, "engine", "data"), "on": True}); refused = False
except urllib.error.HTTPError as e:
    refused = e.code == 400
ok("the parts folder itself is refused", refused)
qc = api("GET", "/api/parts/demo0")["qty"]; st.copies_do({"action": "set", "dir": usb, "on": True}); zf = os.path.join(usb, f"PLT-Inventory-copy-{datetime.date.today()}.zip")
ok("a copy in another place", wait(lambda: os.path.isfile(zf) and not st.busy) and zipfile.ZipFile(zf).testzip() is None and len(json.loads(zipfile.ZipFile(zf).read("data/parts.json"))) == 9, os.listdir(usb))
ok("nothing else is left there, and it is an ordinary folder", os.listdir(usb) == [os.path.basename(zf)] and st.cp["kind"] == "folder" and st.cp["there"] and not st.cp["err"], (os.listdir(usb), st.cp))
had_exe = eng.exe; eng.exe = os.path.join(ROOT, "engine", "PLT-Inventory.exe"); st.again(); rest(); ok("the page says safe in 2 places", any("safe in 2 places" in x.text() for x in st.findChildren(P.QLabel) if x.isVisible()), [x.text() for x in st.findChildren(P.QLabel) if x.isVisible()][:6]); shot("backups", win); eng.exe = had_exe
api("POST", "/api/parts/demo0/adjust", {"delta": -20}); st.copies_do({"action": "back", "name": os.path.basename(zf)})
ok("put back", wait(lambda: not st.busy and api("GET", "/api/parts")["parts"]["demo0"]["qty"] == qc) and len(glob.glob(os.path.join(ROOT, "engine", "data", "backups", "before-put-back-*.zip"))) == 1)
ok("the app shows the parts of the copy", wait(lambda: eng.parts.get("demo0", {}).get("qty") == qc), eng.parts.get("demo0"))
os.rename(usb, usb + " away"); ok("a stick that is pulled out is noticed", wait(lambda: st.ask_copies() or rest(.5) or (st.cp["there"] is False), 20), st.cp)
os.rename(usb + " away", usb); st.copies_do({"action": "set", "dir": "", "on": False}); ok("switched off again", wait(lambda: not st.busy and st.cp["dir"] == ""), st.cp); win.close_settings()
late = {**st.cp, "dir": usb, "on": True, "last": int(time.time()) - 9 * 86400, "kind": "usb", "there": False}; win.copies = late; win.set_rights(); rest()
ok("the line that says a copy is late", win.band.isVisible() and "9 days" in win.bandt.text(), win.bandt.text()); shot("late", win); win.copies = None; win.set_rights()

# a guest on another PC, over the encrypted line of Windows itself
import people                                                         # noqa: E402
ok("the owner is known", wait(lambda: eng.know() or rest(.3) or eng.who() == "Bench"), eng.me); win.set_rights()
code = api("POST", "/api/guests", {"action": "add", "name": "Bench", "may": {"out": True, "max": 10}}, URL2)["code"]
for w, name in ((people.AddGuest(win), "add-guest"), (people.YourName(win), "your-name"), (people.Welcome(eng, False), "welcome")):
    w.show(); shot(name, w); w.close()
con = people.Connect(win); con.show(); ok("finds the other PC", wait(lambda: con.at and con.hits[0]["owner"] == "Attic", 40), con.hits)
con.code.setText(code); con.pw.setText("guest-pass"); shot("connect", con); con.join()
ok("the other inventory opens", wait(lambda: eng.away and list(eng.parts) == ["far"] and "Connected" in win.livel.text(), 30), (con.err.text(), win.livel.text())); shot("guest", win)
ok("as a guest with limits", win.band.isVisible() and not win.addb.isVisible() and "price" not in eng.parts["far"])
win.step("far", -1); ok("takes one out there", wait(lambda: api("GET", "/api/parts/far", at=URL2)["qty"] == 29)); h = api("GET", "/api/parts/far", at=URL2)["hist"][0]; ok("under the own name", h["by"] == "Bench", h)
api("POST", "/api/parts/far/adjust", {"delta": 5}, URL2); ok("sees a change there live", wait(lambda: eng.parts["far"]["qty"] == 34))
d = win.places()[0]; win.visit({**d, "fp": "0" * 64}); ok("another PC in its place is refused", wait(lambda: "Another PC answers" in win.toastl.text()), win.toastl.text())
win.go_home(); ok("and back home", wait(lambda: not eng.away and len(eng.parts) == 9 and "Live" in win.livel.text()), win.livel.text())
# a phone signed in on this PC looks into the other inventory: this PC passes it on (app 2.9, engine 1.11)
def phone(path):
    try:
        return json.loads(urllib.request.urlopen(urllib.request.Request(URL + path, headers={"Cookie": cookies[URL] + "; plt_at=" + d["id"]}), timeout=20).read())
    except Exception as e:
        return {"error": str(e)}
ok("the phone can look into the other inventory", wait(lambda: list(phone("/api/parts").get("parts") or []) == ["far"] and phone("/api/away/me").get("who") == "guest"), (phone("/api/away"), phone("/api/parts")))
# a request to the other PC, its answer, and the list on this one
import asks                                                           # noqa: E402
win.asks.add(dict(to=d["id"], title="Bigger buttons", text="So they work with gloves on.", kind="chg", help=2), win.grab().toImage())
ok("a request goes to the other PC", wait(lambda: not win.asks.out) and "Sent to Attic" in win.toastl.text(), (win.asks.out, win.toastl.text()))
q = api("GET", "/api/requests", at=URL2)["requests"]; ok("with its picture", len(q) == 1 and q[0]["pic"] == "jpg" and q[0]["by"] == "Bench", q); print("    kept in", asks.store(), os.listdir(asks.store()))
api("POST", "/api/requests/" + q[0]["id"], {"status": "plan", "answer": "In the next version."}, URL2); win.asks.fetch(d["id"]); ok("the answer comes back", wait(lambda: len(win.asks.news()) == 1), win.asks.news())
for w, name in ((asks.Ask(win, win.grab().toImage()), "request"), (asks.Mine(win), "my-requests")):
    w.show(); shot(name, w); w.close()
win.asks.add(dict(to="", title="Remember the last bin", text="", kind="new", help=3), win.grab().toImage()); ok("one of my own", wait(lambda: win.asks.fresh() == 1), win.asks.inbox)
win.open_old_asks(); ok("the page with its picture", wait(lambda: win.inpage.cur in win.inpage.pics)); shot("requests", win); win.close_settings()
# Support (app 3.12): one button with one name, and its window. Nothing is sent from here: the inbox is the maker's real one
import support                                                        # noqa: E402
ok("the button is called Support", win.reqb.text() == "Support", win.reqb.text())
dk = support.Desk(win, win.grab().toImage()); dk.show(); ok("the Support window opens on a new chat", wait(lambda: dk.cur is None and any(b.text().startswith("Send to") and b.isVisible() for b in dk.findChildren(QPushButton))), [b.text() for b in dk.findChildren(QPushButton)]); shot("support", dk); dk.done(0)
# the owner of the other PC signs in here with the own name and password, no code (app 3.0)
os.environ["PLT_FIND"] = " ".join(u.split("//")[1].replace("localhost", "127.0.0.1") for u in (URL, URL2)); q0 = api("GET", "/api/parts/far", at=URL2)["qty"]
own = people.OwnLogin(win); own.show(); ok("own login: finds the other PC, not this one", wait(lambda: [f["owner"] for f in own.own.hits] == ["Attic"], 40), own.own.hits)
own.own.name.setText("attic"); own.own.pw.setText("wrong-one"); own.sign(); ok("a wrong password is refused", wait(lambda: "don't go together" in own.err.text(), 30), own.err.text())
own.own.pw.setText("windows-check"); shot("own-login", own); own.sign()
ok("in as the owner of the other PC", wait(lambda: eng.away and eng.away.own and list(eng.parts) == ["far"] and "synced" in win.livel.text(), 30), (own.err.text(), win.livel.text())); shot("own", win)
ok("with everything an owner may do", win.addb.isVisible() and "price" in eng.parts["far"] and not win.band.isVisible(), win.bandt.text())
win.step("far", 2); ok("a change is saved there", wait(lambda: api("GET", "/api/parts/far", at=URL2)["qty"] == q0 + 2))
win.go_home(); ok("this PC's own inventory again", wait(lambda: not eng.away and len(eng.parts) == 9 and "not open" in win.bandt.text()), win.bandt.text())
win.drop_place(d["id"]); win.keep_place(P.Place(d)); os.environ["PLT_FIND"] = ""; ok("and the band goes with it", not win.band.isVisible())
win.open_settings("people"); ok("the people page", wait(lambda: st.guests is not None)); shot("people", win); st.open("folder"); ok("the folder page", wait(lambda: st.folders)); rest(); shot("folder", win)
new = os.path.join(ROOT, "Van stock"); people.folder(st, {"action": "make", "name": "Van stock", "dir": new, "with": "zero"})
ok("makes a new inventory and opens it", wait(lambda: len(eng.parts) == 9 and not any(p["qty"] for p in eng.parts.values())) and os.path.isfile(os.path.join(new, "parts.json")), win.toastl.text()); shot("folder-new", win)
rest(1); people.folder(st, {"action": "open", "dir": os.path.join(ROOT, "engine", "data")}); ok("and back to the first one", wait(lambda: eng.parts.get("demo0", {}).get("qty") == 118), win.toastl.text()); win.close_settings()

# the real update page, over https
u, got = win.upd, []
u.check(lambda: got.append(1)); wait(lambda: got, 60)
ok("the update page answers over https", bool(u.checked) and "can't reach" not in u.error, u.error); print("    it said:", u.error or u.app or "nothing newer")

# a place and size for the next start
win.showNormal(); win.resize(1180, 690); win.move(30, 40); rest(); win.close(); again = P.Main(eng, s); room = app.primaryScreen().availableGeometry()
fits = room.contains(win.frameGeometry()); print("    the window fits on this screen:", fits)
ok("opens where it was left", again.geometry() == win.geometry() if fits else room.contains(again.geometry()), (again.geometry(), win.geometry(), room))
if os.name == "nt":
    q = subprocess.Popen([os.path.join(ROOT, "qt", "python", "pythonw.exe"), "-I", os.path.join(APP, "plt_qt.py")]); rest(8)
    subprocess.run(["taskkill", "/PID", str(q.pid)], capture_output=True)            # asks it to close, as the cross in the corner does
    try:
        code = q.wait(20)
    except subprocess.TimeoutExpired:
        code = "it did not close"; q.kill()
    ok("starts and closes normally", code == 0, code)
crash = os.path.join(os.path.expanduser("~"), "plt-inventory-qt-error.txt")
ok("no errors", not errors and not os.path.exists(crash), (errors, open(crash).read() if os.path.exists(crash) else ""))
# whole updates with the real program, pressed by its own buttons: every old window has to go
newest = max((os.path.basename(x)[14:-4] for x in glob.glob(os.path.join(ENGINES, "PLT-Inventory-*.exe"))), key=lambda v: [int(n) for n in v.split(".")])
here = os.path.dirname(os.path.abspath(__file__)); want = os.path.basename(ZIP).rsplit("-", 1)[1][:-4]; sys.stdout.flush()
done = subprocess.run([sys.executable, os.path.join(here, "chain.py"), ROOT, os.path.dirname(os.path.abspath(ZIP)), ENGINES, "2.6", want, "1.9", newest]); ok("the whole update, and a first start", done.returncode == 0)
print("pictures:", [os.path.basename(x) for x in glob.glob(SHOTS + "/*")], "\n", "FAILED" if bad else "all good", flush=True)
P.leave(int(bad > 0))
