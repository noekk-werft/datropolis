"""Datropolis: your folders as a neon city.

Runs a small web server that only this computer can reach (127.0.0.1) and shows the city in its own window.
It opens files on click, but only inside the scanned folder, and it never starts programs or scripts.
It never moves, changes or deletes anything outside its own data folder.

Usage:  Datropolis.exe [folder]     or     python datropolis.py [folder]
"""
import ctypes
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import scanner

VERSION = "1.0.0"
APP = "datropolis"
PORT = 8790
WEB = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "web"
DATA = Path(os.environ.get("DATROPOLIS_DATA") or
            Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "Datropolis")
IDLE = 300  # seconds without a sign of life from a browser tab before the server stops
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2", ".ogg": "audio/ogg"}
PAGES = {"/index.html", "/lib/three.min.js", "/music.ogg"} | {
    f"/fonts/chakra-petch-latin-{w}-normal.woff2" for w in (400, 500, 600, 700)}
# Everything that would run something when opened
NEVER_RUN = set("exe com bat cmd ps1 psm1 vbs vbe vb js jse wsf wsh wsc sct msi msp mst msix appx msixbundle "
                "appinstaller application scr pif reg inf lnk url website hta cpl jar py pyw pyz pyzw msc chm "
                "gadget rdp scf settingcontent-ms library-ms search-ms diagcab iso img vhd vhdx".split())
KEY = secrets.token_urlsafe(24)
last_seen = time.monotonic()
lock = threading.Lock()


class Refused(Exception):
    """Carries a message code that the page translates."""


def read_json(name, default):
    try:
        return json.loads((DATA / name).read_text("utf-8"))
    except (OSError, ValueError):
        return default


def write_data(name, text):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = DATA / (name + ".tmp")
    tmp.write_text(text, "utf-8")
    os.replace(tmp, DATA / name)


def change_settings(**values):
    with lock:
        write_data("settings.json", json.dumps(read_json("settings.json", {}) | values, ensure_ascii=False))


# ---------- Opening files ----------
def check(path):
    """Absolute path if it exists inside the scanned folder."""
    # While reading, the city already shows the new folder
    root = job["root"] if job["running"] else read_json("settings.json", {}).get("root")
    if not root or not isinstance(path, str) or not path or "\0" in path or '"' in path:
        raise Refused("outside")
    p = os.path.abspath(path)
    try:
        inside = os.path.normcase(os.path.commonpath([root, p])) == os.path.normcase(os.path.abspath(root))
    except ValueError:
        inside = False
    if not inside or (os.name == "nt" and ":" in p[2:]):
        raise Refused("outside")
    if not os.path.exists(p):
        raise Refused("gone")
    return p


def open_path(path, reveal=False):
    p = check(path)
    if os.path.isdir(p) and not reveal:
        os.startfile(p)
        return "opened"
    ext = os.path.splitext(p.rstrip(". "))[1][1:].lower()
    if reveal or ext in NEVER_RUN:
        subprocess.Popen(f'explorer.exe /select,"{p}"')
        return "revealed" if reveal else "program"
    os.startfile(p)
    return "opened"


def save_marks(marks):
    fields = {"p": str, "s": int, "k": int, "a": int, "t": str}
    if not isinstance(marks, list) or not all(
            isinstance(m, dict) and all(isinstance(m.get(f), t) for f, t in fields.items()) for m in marks):
        raise Refused("bad")
    with lock:
        write_data("marks.json", json.dumps([{f: m[f] for f in fields} for m in marks], ensure_ascii=False, indent=1))


# ---------- Choosing and scanning a folder ----------
def pick_folder(title):
    """Windows folder dialog. Returns a path, or None if the person cancelled."""
    from ctypes import wintypes as w

    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]

    def guid(text):
        g = GUID()
        ole.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(g))
        return g

    def call(obj, index, *args):
        types = [type(a) for a in args]
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[index])(obj, *args)

    ole, user = ctypes.WinDLL("ole32"), ctypes.WinDLL("user32")
    user.GetForegroundWindow.restype = ctypes.c_void_p
    ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole.CoInitializeEx(None, 2)
    dialog = ctypes.c_void_p()
    try:
        clsid, iid = guid("{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}"), guid("{42F85136-DB7E-439C-85F1-E4075D135FC8}")
        if ole.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(dialog)):
            raise Refused("dialog")
        call(dialog, 9, w.DWORD(0x20 | 0x40))  # SetOptions: pick folders, file system only
        call(dialog, 17, ctypes.c_wchar_p(title))  # SetTitle
        if call(dialog, 3, ctypes.c_void_p(user.GetForegroundWindow())):  # Show
            return None
        item, name = ctypes.c_void_p(), ctypes.c_void_p()
        call(dialog, 20, ctypes.pointer(item))  # GetResult
        call(item, 5, ctypes.c_uint(0x80058000), ctypes.pointer(name))  # GetDisplayName: file system path
        path = ctypes.wstring_at(name.value)
        ole.CoTaskMemFree(name)
        call(item, 2)
        return path
    finally:
        if dialog:
            call(dialog, 2)
        ole.CoUninitialize()


job = {"running": False, "root": "", "error": "", "scan": None}


def start_scan(path):
    path = str(path).strip().strip('"')
    if len(path) == 2 and path[1] == ":":
        path += "\\"
    path = os.path.abspath(path)
    if not os.path.isdir(path):
        raise Refused("nofolder")
    with lock:
        if job["running"]:
            raise Refused("busy")
        job.update(running=True, root=path, error="", scan=scanner.Scan(path))

    def work(scan):
        try:
            if not scan.run():
                job["error"] = "cancelled"
            elif scan.tree.denied:
                job["error"] = "denied"
            else:
                write_data("scan.js", "window.SCAN=" + scan.dump() + ";\n")
                change_settings(root=path)
        except Exception as e:  # the page must never wait forever
            job["error"] = f"failed:{type(e).__name__}"
        finally:
            job.update(running=False, scan=None)

    threading.Thread(target=work, args=(job["scan"],), daemon=True).start()


def look(names):
    """What a running scan knows so far: the folders on the way (up) and the wanted folder with two levels below."""
    scan = job["scan"]
    if not scan or not isinstance(names, list):
        return None
    while names and scan.find(names) is None:
        names = names[:-1]
    folder = scan.find(names)
    up, f = [], folder.parent
    while f:
        up.insert(0, f.node(0))
        f = f.parent
    return {"up": up, "node": folder.node(2), "stats": dict(scan.stats)}


# ---------- Web server ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body, mime="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(code)
        for k, v in {"Content-Type": mime, "Content-Length": str(len(body)), "Cache-Control": "no-store",
                     "Cross-Origin-Resource-Policy": "same-origin", "X-Content-Type-Options": "nosniff",
                     "X-Frame-Options": "DENY"}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def foreign(self):
        # Other web sites must neither read folder names nor open anything
        host = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") != host or self.headers.get("Origin", "http://" + host) != "http://" + host

    def do_GET(self):
        global last_seen
        if self.foreign():
            return self.reply(403, "no")
        if self.path == "/id":
            return self.reply(200, {"app": APP, "version": VERSION})
        way = "/index.html" if self.path == "/" else self.path
        same = self.headers.get("Sec-Fetch-Site", "same-origin") == "same-origin"
        if way == "/data/scan.js" and same and not job["running"]:
            file = DATA / "scan.js"
        elif way == "/index.html" or way in PAGES and same:
            file = WEB / way[1:]
        else:
            return self.reply(404, "missing")
        if not file.is_file():
            return self.reply(404, "missing")
        last_seen = time.monotonic()
        body = file.read_bytes()
        if way == "/index.html":
            saved = read_json("settings.json", {})
            app = {"key": KEY, "version": VERSION, "lang": saved.get("lang"), "glow": saved.get("glow", True),
                   "music": saved.get("music", False), "menu": in_start_menu(saved),
                   "reading": job["root"] if job["running"] else None}
            body = body.replace(b"<!--APP-->", f"<script>window.APP={json.dumps(app).replace('<', chr(92) + 'u003c')}</script>".encode(), 1)
        self.reply(200, body, MIME[file.suffix])

    def do_POST(self):
        global last_seen
        if self.foreign() or not secrets.compare_digest(self.headers.get("X-Key", "").encode(), KEY.encode()):
            return self.reply(403, "reload")
        last_seen = time.monotonic()
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 <= n < 20_000_000:
                raise Refused("bad")
            self.reply(200, self.act(json.loads(self.rfile.read(n) or b"{}")))
        except Refused as e:
            self.reply(400, str(e))
        except OSError as e:
            self.reply(400, f"failed:{e.strerror or e}")
        except (ValueError, KeyError, TypeError, AttributeError):
            self.reply(400, "bad")

    def act(self, d):
        if self.path == "/pulse":
            return "ok"
        if self.path == "/open":
            return open_path(d["path"], bool(d.get("reveal")))
        if self.path == "/marks":
            return read_json("marks.json", [])
        if self.path == "/marks/save":
            return save_marks(d["marks"]) or "ok"
        if self.path == "/settings":
            allowed = {"lang": ("de", "en"), "glow": (True, False), "music": (True, False)}
            if not d or any(k not in allowed or v not in allowed[k] for k, v in d.items()):
                raise Refused("bad")
            return change_settings(**d) or "ok"
        if self.path == "/startmenu":
            add_to_start_menu()
            return "ok"
        if self.path == "/scan":
            path = d.get("path") or (read_json("settings.json", {}).get("root") if d.get("again")
                                     else pick_folder(str(d.get("title", "Datropolis"))))
            if path:
                start_scan(path)
            return "started" if path else "none"
        if self.path == "/scan/status":
            scan = job["scan"]
            return {"running": job["running"], "error": job["error"], "files": scan.stats["files"] if scan else 0}
        if self.path == "/scan/look":
            return look(d.get("names", []))
        if self.path == "/scan/cancel":
            if scan := job["scan"]:
                scan.cancelled = True
            return "ok"
        raise Refused("bad")


# ---------- Window and life cycle ----------
def edge():
    for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        exe = Path(os.environ.get(base, "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        if os.environ.get(base) and exe.is_file():
            return str(exe)
    return shutil.which("msedge")


def show(address):
    """Own window through Edge, which every Windows 10 and 11 has. Otherwise a tab in the default browser."""
    exe = edge() if os.name == "nt" else None
    if exe:
        try:
            return subprocess.Popen([exe, f"--app={address}", f"--user-data-dir={DATA / 'window'}", "--no-first-run",
                                     "--no-default-browser-check", "--disable-background-mode", "--disable-sync",
                                     "--window-size=1400,860"])
        except OSError:
            pass
    webbrowser.open(address)
    return None


def own_start():
    """Program, arguments and icon that start this Datropolis."""
    here = Path(__file__).resolve()
    icon = next((p for p in (here.parent / "icon.ico", here.parent / "tools" / "icon.ico") if p.is_file()), None)
    return str(Path(sys.executable).with_name("pythonw.exe")), f'"{here}"', str(icon or sys.executable)


def start_menu():
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Datropolis.lnk"


def in_start_menu(saved):
    return os.name != "nt" or saved.get("menu") == own_start()[1] and start_menu().is_file()


def add_to_start_menu(target=None):
    """Only when the user asks for it. A shortcut with our identity gives the taskbar the right icon and start command,
    otherwise Windows pins Edge."""
    class GUID(ctypes.Structure):
        _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]

    class KEYNAME(ctypes.Structure):
        _fields_ = [("fmt", GUID), ("pid", ctypes.c_uint32)]

    class VALUE(ctypes.Structure):
        _fields_ = [("vt", ctypes.c_ushort), ("r", ctypes.c_ushort * 3), ("text", ctypes.c_wchar_p),
                    ("pad", ctypes.c_void_p)]

    def guid(text):
        g = GUID()
        ole.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(g))
        return g

    def call(obj, index, *args):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        kinds = [type(a) for a in args]
        result = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(table[index])(obj, *args)
        if result < 0 and index != 2:
            raise Refused("shortcut")

    ole, text = ctypes.WinDLL("ole32"), ctypes.c_wchar_p
    program, arguments, icon = own_start()
    link, store, file = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    ole.CoInitializeEx(None, 2)
    try:
        kind, iid = guid("{00021401-0000-0000-C000-000000000046}"), guid("{000214F9-0000-0000-C000-000000000046}")
        if ole.CoCreateInstance(ctypes.byref(kind), None, 1, ctypes.byref(iid), ctypes.byref(link)):
            raise Refused("shortcut")
        call(link, 20, text(program))
        call(link, 11, text(arguments))
        call(link, 9, text(str(Path(__file__).resolve().parent)))
        call(link, 7, text("Datropolis"))
        call(link, 17, text(icon), ctypes.c_int(0))
        call(link, 0, ctypes.pointer(guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")), ctypes.pointer(store))
        key = KEYNAME(guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"), 5)
        call(store, 6, ctypes.pointer(key), ctypes.pointer(VALUE(31, (0, 0, 0), "noekk-werft.Datropolis", None)))
        call(store, 7)
        call(link, 0, ctypes.pointer(guid("{0000010B-0000-0000-C000-000000000046}")), ctypes.pointer(file))
        call(file, 6, text(str(target or start_menu())), ctypes.c_int(1))
    finally:
        for obj in (file, store, link):
            if obj:
                call(obj, 2)
        ole.CoUninitialize()
    if not target:
        change_settings(menu=arguments)


named = set()


def renew_button(ole, hwnd, GUID):
    """The taskbar reads the identity when it makes the button. ITaskbarList takes the button away and adds it again."""
    kind, iid, bar = GUID(), GUID(), ctypes.c_void_p()
    ole.CLSIDFromString("{56FDF344-FD6D-11D0-958A-006097C9A090}", ctypes.byref(kind))
    ole.CLSIDFromString("{56FDF342-FD6D-11D0-958A-006097C9A090}", ctypes.byref(iid))
    if ole.CoCreateInstance(ctypes.byref(kind), None, 1, ctypes.byref(iid), ctypes.byref(bar)):
        return
    table = ctypes.cast(bar, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    plain = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)
    window = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p)
    plain(table[3])(bar)  # HrInit
    for step in (5, 4, 6):  # DeleteTab, AddTab, ActivateTab
        window(table[step])(bar, hwnd)
    plain(table[2])(bar)  # Release


def name_windows(pid):
    """Tells Windows that the Edge windows of this process belong to Datropolis. Without this, pinning to the taskbar
    pins Edge with the Edge icon."""
    from ctypes import wintypes as w

    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]

    class KEYNAME(ctypes.Structure):
        _fields_ = [("fmt", GUID), ("pid", w.DWORD)]

    class VALUE(ctypes.Structure):  # PROPVARIANT with a text
        _fields_ = [("vt", w.USHORT), ("r1", w.USHORT), ("r2", w.USHORT), ("r3", w.USHORT),
                    ("text", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]

    ole, shell, user = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32"), ctypes.WinDLL("user32")
    program, arguments, icon = own_start()
    command, icon = f'"{program}" {arguments}', f"{icon},0"
    texts = {2: command, 3: icon, 4: "Datropolis", 5: "noekk-werft.Datropolis"}  # relaunch command, icon, name, app id
    found = []

    @ctypes.WINFUNCTYPE(w.BOOL, ctypes.c_void_p, ctypes.c_void_p)
    def each(hwnd, _):
        owner = w.DWORD()
        user.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(ctypes.c_void_p(hwnd)):
            found.append(hwnd)
        return True

    user.EnumWindows(each, None)
    fmt, iid = GUID(), GUID()
    ole.CLSIDFromString("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}", ctypes.byref(fmt))
    ole.CLSIDFromString("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}", ctypes.byref(iid))
    ole.CoInitializeEx(None, 2)
    try:
        for hwnd in found:
            store = ctypes.c_void_p()
            if shell.SHGetPropertyStoreForWindow(ctypes.c_void_p(hwnd), ctypes.byref(iid), ctypes.byref(store)):
                continue
            table = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            put = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(table[6])
            for number, text in texts.items():
                put(store, ctypes.byref(KEYNAME(fmt, number)), ctypes.byref(VALUE(31, 0, 0, 0, text)))
            ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(table[7])(store)  # Commit
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(store)  # Release
            if hwnd not in named:
                named.add(hwnd)
                renew_button(ole, hwnd, GUID)
    finally:
        ole.CoUninitialize()


def ask(address, way, key=None, data=None):
    req = urllib.request.Request(address + way, None if key is None else json.dumps(data or {}).encode(),
                                 {} if key is None else {"X-Key": key})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=3) as r:
        return json.loads(r.read())


def already_running(folder):
    """Hands over to a running Datropolis, if there is one."""
    s = read_json("session.json", {})
    try:
        address = f"http://127.0.0.1:{int(s['port'])}/"
        if ask(address, "id")["app"] != APP:
            return False
        if folder:
            ask(address, "scan", s["key"], {"path": folder})
    except (OSError, ValueError, KeyError, TypeError):
        return False
    show(address)
    return True


def main(argv):
    folder = next((a for a in argv if not a.startswith("--")), None)
    if already_running(folder):
        return 0
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)  # port taken by something else
    address = f"http://127.0.0.1:{server.server_port}/"
    write_data("session.json", json.dumps({"port": server.server_port, "key": KEY}))
    if folder:
        try:
            start_scan(folder)
        except Refused:
            pass
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if "--no-window" in argv:
        window = None
    else:
        window = show(address)
    born = time.monotonic()
    while True:
        time.sleep(1 if not window or time.monotonic() - born > 20 else 0.25)
        if window and window.poll() is None:
            try:
                name_windows(window.pid)
            except (OSError, AttributeError, ctypes.ArgumentError):
                pass  # only the taskbar icon would be wrong
            continue
        if job["running"]:
            continue
        # Window closed: a tab elsewhere may still be in use. Edge can also hand over to a running process at once.
        closed = window and time.monotonic() - born > 15
        if time.monotonic() - last_seen > (45 if closed else IDLE):
            break
    (DATA / "session.json").unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    if sys.stdout is None:  # windowed exe has no console
        sys.stdout = sys.stderr = open(os.devnull, "w")
    sys.exit(main(sys.argv[1:]))
