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
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2"}
PAGES = {"/index.html", "/lib/three.min.js"} | {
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
    root = read_json("settings.json", {}).get("root")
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


job = {"running": False, "files": 0, "root": "", "error": "", "cancel": False}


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
        job.update(running=True, files=0, root=path, error="", cancel=False)

    def work():
        try:
            tree, stats = scanner.scan(path, lambda n: job.update(files=n), lambda: job["cancel"])
            if tree.get("x"):
                raise Refused("denied")
            data = {"time": int(time.time() * 1000), "stats": stats, "tree": tree}
            write_data("scan.js", "window.SCAN=" + json.dumps(data, separators=(",", ":")) + ";\n")
            change_settings(root=path)
        except scanner.Cancelled:
            job["error"] = "cancelled"
        except Refused as e:
            job["error"] = str(e)
        except Exception as e:  # the page must never wait forever
            job["error"] = f"failed:{type(e).__name__}"
        finally:
            job["running"] = False

    threading.Thread(target=work, daemon=True).start()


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
        if way == "/data/scan.js" and same:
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
            app = {"key": KEY, "version": VERSION, "lang": read_json("settings.json", {}).get("lang")}
            body = body.replace(b"<!--APP-->", f"<script>window.APP={json.dumps(app)}</script>".encode(), 1)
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
        if self.path == "/lang":
            if d["lang"] not in ("de", "en"):
                raise Refused("bad")
            return change_settings(lang=d["lang"]) or "ok"
        if self.path == "/scan":
            path = d.get("path") or (read_json("settings.json", {}).get("root") if d.get("again")
                                     else pick_folder(str(d.get("title", "Datropolis"))))
            if path:
                start_scan(path)
            return "started" if path else "none"
        if self.path == "/scan/status":
            return {k: job[k] for k in ("running", "files", "root", "error")}
        if self.path == "/scan/cancel":
            job["cancel"] = True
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
        time.sleep(1)
        if job["running"] or (window and window.poll() is None):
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
