"""Presses the buttons inside the real app, for tests. Does nothing unless PLT_DRIVE names a file with what to do: {"do": "update" | "back" | "close" | "", "from": version}."""
import json
import os
import sys
import threading
import time


def tell(text):
    with open(os.environ["PLT_DRIVE"] + ".log", "a", encoding="utf-8") as f:
        f.write(f"{os.getpid()} {text}\n")


def watch():
    while "plt_app" not in sys.modules or not hasattr(sys.modules["plt_app"], "start"):
        time.sleep(.1)
    P = sys.modules["plt_app"]
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QPushButton
    while not (QApplication.instance() and hasattr(QApplication.instance(), "boot")):
        time.sleep(.1)
    app, seen, done, done2 = QApplication.instance(), [], [], []

    def look():
        for w in app.topLevelWidgets():
            if type(w).__name__ == "YourName" and w.isVisible() and "name" not in done2:
                done2.append("name"); w.name.setText("Bench"); w.go(); tell("gave a name")
            if type(w).__name__ == "Welcome" and w.isVisible() and "welcome" not in done2 and "Looking" not in w.sub["this"]:
                done2.append("welcome"); w.name.setText("Bench"); [e.setText("bench-pass") for e in w.pw]; w.choose("new"); tell("welcome " + w.path.text()); w.start(); QTimer.singleShot(4000, w, lambda: tell("it says " + w.err.text()))
        win = getattr(app.boot, "win", None)
        if not win or not win.isVisible():
            return
        if not seen:
            seen.append(1); tell(f"open {P.VERSION}")
            for w in app.topLevelWidgets():
                if isinstance(w, P.UpdateDialog):
                    w.reject()                                       # the note about what is new
        try:
            want = json.load(open(os.environ["PLT_DRIVE"], encoding="utf-8"))
        except (OSError, ValueError):
            return
        if done or want.get("from") != P.VERSION:
            return
        if want["do"] == "update" and not win.upd.app:
            return win.upd.check()
        done.append(1)
        if want["do"] == "close":
            tell("press the X")
            return win.windowHandle().close()                       # what the cross in the corner does

        def press():
            d = next(w for w in app.topLevelWidgets() if isinstance(w, P.UpdateDialog) and w.isVisible())
            b = d.go if want["do"] == "update" else d.back
            tell(f"press {b.text()}"); b.click()
        QTimer.singleShot(700, app, press)
        for b in win.findChildren(QPushButton):
            if b is win.updb:
                b.click()                                            # opens the update window and stays in it

    while True:
        time.sleep(1)
        QTimer.singleShot(0, app, look)


if os.environ.get("PLT_DRIVE"):
    threading.Thread(target=watch, daemon=True).start()
