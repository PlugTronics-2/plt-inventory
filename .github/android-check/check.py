# Installs the newest PLT-Inventory.apk on an Android emulator and uses it like a person would,
# against the real PLT Inventory program with made-up parts.
import base64, glob, gzip, io, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
import xml.etree.ElementTree as ET
from http.cookiejar import CookieJar

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG = 'com.plugtronics.inventory'
PW = 'phonecheck1'
BASE = 'http://127.0.0.1:8090'
bad = []

def ok(name, cond, more=''):
    print(('  ok  ' if cond else 'FAIL  ') + name + ('' if cond or more == '' else '  -> ' + str(more)[:300]), flush=True)
    if not cond: bad.append(name)

def adb(*a, t=60, text=True):
    return subprocess.run(['adb', *a], capture_output=True, text=text, timeout=t).stdout

jar = CookieJar(); opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
def api(method, path, body=None):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    with opener.open(r, timeout=10) as f: return json.loads(f.read() or b'null')

def nodes():
    x = adb('exec-out', 'uiautomator', 'dump', '/dev/tty')
    i = x.find('<?xml'); j = x.rfind('</hierarchy>')
    if i < 0 or j < 0: return []
    out = []
    try:
        for n in ET.fromstring(x[i:j + 12]).iter('node'):
            m = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', n.get('bounds', ''))
            if m: out.append({'t': n.get('text', ''), 'd': n.get('content-desc', ''), 'c': n.get('class', ''), 'p': n.get('package', ''), 'xy': ((int(m[1]) + int(m[3])) // 2, (int(m[2]) + int(m[4])) // 2)})
    except ET.ParseError: pass
    return out

def find(pred, wait=30):
    end = time.time() + wait
    while True:
        for n in nodes():
            if pred(n): return n
        if time.time() > end: return None
        time.sleep(1)

has = lambda s: (lambda n: s.lower() in (n['t'] + ' ' + n['d']).lower())
exact = lambda s: (lambda n: n['t'] == s or n['d'] == s)
def tap(n): adb('shell', 'input', 'tap', str(n['xy'][0]), str(n['xy'][1])); time.sleep(.6)
def top(): return adb('shell', 'dumpsys', 'activity', 'activities') 
def resumed():
    m = re.search(r'(?:mResumedActivity|topResumedActivity|ResumedActivity)[^\n]*? ([\w.]+/[\w.$]+)', top()); return m[1] if m else ''
def alive(): return adb('shell', 'pidof', PKG).strip() != ''

def start():
    # Android holds back a start for some seconds after the Home key, so ask until the app is in front
    for go in range(5):
        print('start:', adb('shell', 'am', 'start', '-W', '-n', PKG + '/.MainActivity').strip().replace('\n', ' / ')[:300], flush=True)
        time.sleep(3)
        if alive() and resumed().startswith(PKG + '/'): return
        print('not in front yet:', resumed(), flush=True); time.sleep(4)

def front():
    # the test phone updates Google's services while we test and Android then ends every app that uses their fonts, ours too: open it again
    if alive() and resumed().startswith(PKG + '/'): return
    print('the app was ended by the phone, opening it again:', resumed(), flush=True)
    start(); find(has('AAA-TEST-RES-10K'), 40)

def pic(name):
    try:
        from PIL import Image
        png = adb('exec-out', 'screencap', '-p', text=False)
        im = Image.open(io.BytesIO(png)).convert('RGB'); im.thumbnail((540, 1200))
        b = io.BytesIO(); im.save(b, 'JPEG', quality=60); s = base64.b64encode(b.getvalue()).decode()
        for i in range(0, len(s), 4000): print('PIC', name, s[i:i + 4000])
        sys.stdout.flush()
    except Exception as e: print('no picture', name, e)

def texts(): return ' | '.join(sorted({(n['t'] or n['d']) for n in nodes() if n['t'] or n['d']}))[:1500]

def main():
    apks = sorted(glob.glob(os.path.join(ROOT, 'download', 'android', '*.apk')), key=lambda p: [int(x) for x in re.findall(r'\d+', os.path.basename(p))])
    ok('an install file is there', bool(apks))
    if not apks: return
    apk = apks[-1]; print('testing', os.path.basename(apk), os.path.getsize(apk), 'bytes')
    # the PC side
    work = tempfile.mkdtemp(); eng = os.path.join(work, 'engine')
    with gzip.open(os.path.join(HERE, 'engine-linux.gz')) as f, open(eng, 'wb') as o: shutil.copyfileobj(f, o)
    os.chmod(eng, 0o755)
    pc = subprocess.Popen([eng, '--no-open', '--port', '8090', '--data', os.path.join(work, 'data')])
    for _ in range(100):
        try: api('GET', '/api/state'); break
        except Exception: time.sleep(.2)
    api('POST', '/api/setup', {'password': PW})
    now = int(time.time() * 1000)
    for i, (n, c, loc, q) in enumerate([('AAA-TEST-RES-10K', 'Resistors', 'BIN-7', 40), ('BBB-TEST-MCU', 'ICs', 'BIN-7', 3), ('CCC-TEST-SCREW', 'Screws', 'BIN-8', 0)]):
        api('PUT', '/api/parts/test%d' % i, {'name': n, 'cat': c, 'loc': loc, 'qty': q, 'min': 0, 'val': '', 'pkg': '', 'note': '', 'thumb': '', 'drawn': True, 'hist': [], 'createdAt': now, 'updatedAt': now})
    try:
        adb('logcat', '-c')
        out = subprocess.run(['adb', 'install', '-r', apk], capture_output=True, text=True, timeout=180)
        ok('Android installs it', 'Success' in out.stdout, out.stdout + out.stderr)
        start()
        n = find(has('Type the password'), 150)
        ok('finds the PC by itself and asks for the password', n is not None, texts()); pic('1-found')
        box = find(lambda n: n['c'] == 'android.widget.EditText' and n['p'] == PKG, 10)
        ok('password box', box is not None, texts())
        if box: tap(box); adb('shell', 'input', 'text', PW); time.sleep(.5)
        go = find(exact('Sign in'), 5)
        if go: tap(go)
        else: adb('shell', 'input', 'keyevent', '66')
        ok('signs in and lists the parts', find(has('AAA-TEST-RES-10K'), 40) is not None, texts()); pic('2-list')
        ok('all three parts show', all(find(has(x), 5) for x in ('BBB-TEST-MCU', 'CCC-TEST-SCREW')))
        front()
        plus = find(exact('Put one in'), 10)
        ok('plus button', plus is not None, texts())
        if plus:
            tap(plus); time.sleep(2.5)
            d = api('GET', '/api/parts')['parts']['test0']
            ok('a tap on + reaches the PC', d['qty'] == 41 and d['hist'][0].get('by') == 'Phone', [d['qty'], d['hist'][:1]])
        api('POST', '/api/parts/test1/adjust', {'delta': 120, 'by': 'PC'})
        front()
        ok('a change on the PC shows on the phone', find(exact('123'), 15) is not None, texts())
        # closed and opened again
        adb('shell', 'input', 'keyevent', 'KEYCODE_HOME'); time.sleep(2)
        adb('shell', 'am', 'force-stop', PKG); time.sleep(3)
        start()
        if find(has('AAA-TEST-RES-10K'), 40) is None: front()
        ok('still signed in after closing the app', find(has('AAA-TEST-RES-10K'), 40) is not None and find(has('Type the password'), 1) is None, texts())
        if bad:
            print('now:', resumed(), 'running' if alive() else 'NOT running', flush=True)
            keep = re.compile(r'plugtronics|has died|FATAL EXCEPTION|Fatal signal|Force stopping|am_kill|WIN DEATH|am_proc_died|am_finish|am_crash|ANR in|lowmemorykiller|Killing \\d+')
            for l in [l for l in adb('logcat', '-d', '-b', 'all', t=120).splitlines() if keep.search(l) and 'crashrecovery' not in l][-90:]: print('LOG', l[:300])
        # one part, and the camera for a photo
        front()
        row = find(has('BBB-TEST-MCU'), 30)
        if row: tap(row)
        cam = find(exact('Take photo'), 15)
        if cam is None and not (alive() and resumed().startswith(PKG + '/')):  # ended by the phone in between: once more
            front(); row = find(has('BBB-TEST-MCU'), 30)
            if row: tap(row)
            cam = find(exact('Take photo'), 15)
        ok('a part opens', cam is not None, texts()); pic('3-part')
        if cam:
            tap(cam)
            a = find(has('While using the app'), 15)
            ok('Android asks to allow the camera', a is not None, texts())
            if a: tap(a)
            time.sleep(6); r = resumed()
            ok('Take photo opens the camera app', r != '' and not r.startswith(PKG + '/'), r); pic('4-camera')
            for _ in range(3):
                if resumed().startswith(PKG + '/'): break
                adb('shell', 'input', 'keyevent', 'KEYCODE_BACK'); time.sleep(2)
            ok('back in the app afterwards', resumed().startswith(PKG + '/') and alive(), resumed())
        adb('shell', 'input', 'keyevent', 'KEYCODE_BACK'); time.sleep(1.5)
        ok('Back closes the part, not the app', find(exact('Scan'), 10) is not None and resumed().startswith(PKG + '/'), texts())
        # the scanner
        front()
        tab = find(exact('Scan'), 20)
        if tab: tap(tab)
        b = find(exact('Scan a label'), 15)
        ok('scan page', b is not None, texts())
        if b:
            tap(b); time.sleep(1)
            a = find(has('While using the app'), 4)
            if a: tap(a)
            n = find(has('Point at a bin label'), 20); time.sleep(4)
            ok('the scanner opens with the camera running', n is not None and 'ScanActivity' in resumed() and alive(), resumed() + ' ' + texts()); pic('5-scanner')
            c = find(exact('Close'), 5)
            if c: tap(c)
            time.sleep(1.5)
            ok('Close goes back to the app', 'MainActivity' in resumed() and alive(), resumed())
        # a photo of a supplier's label: made here with made-up numbers, turned sideways like a phone photo can be
        try:
            import barcode, http.server, threading
            from barcode.writer import ImageWriter
            from PIL import Image
            sheet = Image.new('RGB', (1500, 2000), 'white'); y = 120
            for t in ('PO_TEST_0101', '027', '81-ZZLABEL476MH13', 'ZZLABEL476MH13L', '35', '085450000'):
                im = barcode.get('code128', t, writer=ImageWriter()).render({'module_width': 0.45, 'module_height': 9, 'write_text': False, 'quiet_zone': 4})
                sheet.paste(im, (90, y)); y += im.height + 90
            big = Image.new('RGB', (3000, 4000), (40, 40, 40)); big.paste(sheet.rotate(3, expand=True, fillcolor=(40, 40, 40)), (600, 900))
            d = tempfile.mkdtemp(); big.rotate(90, expand=True).save(os.path.join(d, 'label.jpg'), quality=85)
            srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8091), lambda *a: http.server.SimpleHTTPRequestHandler(*a, directory=d))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            front()
            adb('shell', 'am', 'start', '-n', PKG + '/.MainActivity', '-e', 'labeltest', 'http://10.0.2.2:8091/label.jpg')
            got = find(has('Nothing saved yet'), 40) is not None and find(has('ZZLABEL476MH13L'), 10) is not None
            ok('a label photo is read on the phone and fills a new part', got and find(has('35, How many'), 5) is not None, texts()); pic('7-label')
            adb('shell', 'input', 'keyevent', 'KEYCODE_BACK'); time.sleep(1.5)
        except Exception as e:
            ok('a label photo is read on the phone and fills a new part', False, repr(e))
        # a label with only a square 2D code, like Digi-Key prints: made here with made-up numbers
        try:
            from ppf.datamatrix import DataMatrix
            from PIL import Image, ImageDraw
            m = DataMatrix('[)>\x1e06\x1dP99-ZZDKPART120RLCT-ND\x1d1PZZDKPART120RL\x1dKPO_TEST_0202\x1d1K60000001\x1d10K70000001\x1d11K1\x1d4LTW\x1dQ10\x1d11ZPICK').matrix
            n = len(m); mod = 9; q = mod * 3; code = Image.new('L', (n * mod + 2 * q,) * 2, 255); dr = ImageDraw.Draw(code)
            for y, row in enumerate(m):
                for x, v in enumerate(row):
                    if v: dr.rectangle([q + x * mod, q + y * mod, q + (x + 1) * mod - 1, q + (y + 1) * mod - 1], fill=0)
            sheet = Image.new('RGB', (1500, 2000), 'white'); sheet.paste(code, (150, 300)); ImageDraw.Draw(sheet).text((150, 1200), 'RES SMD 120 OHM 1% 1/4W 1206   QTY 10', fill='black')
            big = Image.new('RGB', (3000, 4000), (40, 40, 40)); big.paste(sheet.rotate(4, expand=True, fillcolor=(40, 40, 40)), (600, 900)); big.save(os.path.join(d, 'square.jpg'), quality=85)
            front()
            adb('shell', 'am', 'start', '-n', PKG + '/.MainActivity', '-e', 'labeltest', 'http://10.0.2.2:8091/square.jpg')
            got = find(has('Nothing saved yet'), 40) is not None and find(has('ZZDKPART120RL'), 10) is not None
            ok('a label with only a square code is read on the phone', got and find(has('10, How many'), 5) is not None and find(has('Digi-Key'), 3) is not None, texts()); pic('8-square')
            adb('shell', 'input', 'keyevent', 'KEYCODE_BACK'); time.sleep(1.5)
        except Exception as e:
            ok('a label with only a square code is read on the phone', False, repr(e))
        # the background of a photo is removed on the phone itself (a made-up board on a dark cloth)
        try:
            from PIL import Image, ImageDraw
            import random
            random.seed(4); im = Image.new('RGB', (750, 1000), (30, 30, 32)); dr = ImageDraw.Draw(im)
            for _ in range(500): x, y = random.randrange(750), random.randrange(1000); dr.point((x, y), fill=(70, 70, 72))
            board = Image.new('RGBA', (360, 300), (0, 0, 0, 0)); bd = ImageDraw.Draw(board)
            bd.rounded_rectangle([0, 0, 359, 299], 24, fill=(30, 120, 80)); bd.rectangle([120, 90, 240, 210], fill=(25, 25, 25)); bd.rectangle([30, 30, 80, 60], fill=(230, 230, 220)); bd.ellipse([300, 240, 340, 280], fill=(200, 180, 90))
            board = board.rotate(25, expand=True); im.paste(board, (180, 330), board)
            def uri(i, q=80):
                b = io.BytesIO(); i.save(b, 'JPEG', quality=q); return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()
            api('PUT', '/api/photos/test1', {'img': uri(im), 'updatedAt': now + 5}); th = im.crop((0, 125, 750, 875)).resize((144, 144))
            api('PATCH', '/api/parts/test1', {'thumb': uri(th), 'drawn': False, 'icon': None, 'updatedAt': now + 5})
            before = api('GET', '/api/photos/test1')['img']
            front(); tab = find(exact('Parts'), 5)
            if tab: tap(tab)
            row = find(has('BBB-TEST-MCU'), 15)
            if row: tap(row)
            cutb = find(exact('Remove background'), 20)
            ok('a part with a photo offers Remove background', cutb is not None, texts())
            if cutb:
                tap(cutb); done = find(exact('Put background back'), 120) is not None; pic('10-background')
                after = api('GET', '/api/photos/test1')['img']
                res = Image.open(io.BytesIO(base64.b64decode(after.split(',')[1]))).convert('RGB'); w, h = res.size
                cor = [res.getpixel(p) for p in ((2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3))]; mid = res.getpixel((w // 2, h // 2))
                ok('the phone removes the background and saves the photo on the PC', done and after != before and all(min(c) > 235 for c in cor) and max(mid) < 120 and w < 700, [done, (w, h), cor, mid, texts()])
            adb('shell', 'input', 'keyevent', 'KEYCODE_BACK'); time.sleep(1.5)
        except Exception as e:
            ok('the phone removes the background and saves the photo on the PC', False, repr(e))
        more = find(exact('More'), 5)
        if more:
            tap(more); ok('More page shows the PC and the version', find(has('10.0.2.2:8090'), 10) is not None and find(has('Version '), 3) is not None, texts()); pic('6-more')
            grey = find(exact('Grey tile'), 5)
            ok('More has the three tiles behind the icons', grey is not None and find(exact('Light tile'), 2) is not None and find(exact('No tile'), 2) is not None, texts())
            if grey:
                tap(grey); parts_ = find(exact('Parts'), 5); tap(parts_); time.sleep(1.5); pic('6-icons-grey'); tap(find(exact('More'), 5)); tap(find(exact('Light tile'), 5)); pic('6-more-light')
            # Support: the window opens on a new request. Nothing is sent, so the real inbox gets no test chats.
            op = find(exact('Open'), 5)
            ok('More has Write to Support', op is not None and find(exact('Write to Support'), 2) is not None, texts())
            if op:
                tap(op); ok('Support opens on a new request', find(exact('Send to Support'), 8) is not None and find(exact('Something is broken'), 2) is not None, texts()); pic('6-support')
                adb('shell', 'input', 'keyevent', 'KEYCODE_BACK'); time.sleep(1.5)
                ok('Back closes Support', find(exact('Write to Support'), 5) is not None and find(exact('Send to Support'), 1) is None, texts())
        # the update: the app fetches the new file itself and hands it to Android's installer, no browser in between
        try:
            import hashlib as hl, json as js_
            open(os.path.join(d, "new.apk"), "wb").write(open(apk, "rb").read())
            js_.dump({"version": "99.0", 'url': 'http://10.0.2.2:8091/new.apk', 'sha256': hl.sha256(open(apk, 'rb').read()).hexdigest(), 'notes': ['A made-up update.']}, open(os.path.join(d, 'latest.json'), 'w'))
            front()
            adb('shell', 'am', 'start', '-n', PKG + '/.MainActivity', '-e', 'updatetest', 'http://10.0.2.2:8091/latest.json')
            u = find(lambda n: n['t'].lower() == 'update', 20)
            ok('the app offers the update', u is not None and find(has('Version 99.0 is ready'), 3) is not None, texts())
            if u:
                tap(u); r = ''
                for _ in range(20):
                    r = resumed()
                    if 'packageinstaller' in r: break
                    time.sleep(1)
                ok("Update opens Android's installer, not a browser", 'packageinstaller' in r, r + ' ' + str(texts())); pic('9-update')
                for _ in range(3):
                    if resumed().startswith(PKG + '/'): break
                    adb('shell', 'input', 'keyevent', 'KEYCODE_BACK'); time.sleep(2)
        except Exception as e:
            ok("Update opens Android's installer, not a browser", False, repr(e))
        log = adb('logcat', '-d', '-s', 'AndroidRuntime:E', t=120)
        crash = [l for l in log.splitlines() if PKG in l]  # the test tool's own hiccups are not the app's
        ok('the app never crashed', not crash and alive(), '\n'.join(crash[:40]) or 'not running; last log lines: ' + ' / '.join(adb('logcat', '-d', '-t', '40', t=120).splitlines()[-40:]))
    finally:
        pc.kill()

try: main()
except Exception as e:
    import traceback; traceback.print_exc(); bad.append('the check itself: ' + str(e))
print('\n%s' % ('ALL GOOD' if not bad else 'FAILED: ' + '; '.join(bad)))
sys.exit(1 if bad else 0)
