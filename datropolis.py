"""Datropolis: your folders as a neon city.

Runs a small web server that only this computer can reach (127.0.0.1) and shows the city in its own window.
It opens files on click, but only inside the scanned folder, and it never starts programs or scripts.
It never moves or changes anything outside its own data folder. It deletes only if that is switched on in the settings, only
what is on the cleanup list and was confirmed, and only into the Recycle Bin (recycle.py).

Usage:  Datropolis.exe [folder]     or     python datropolis.py [folder]
"""
import ctypes
import gzip
import hashlib
import itertools
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import recycle
import scanner

VERSION = "1.3.0"
APP = "datropolis"
PORT = 8790
WEB = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "web"
DATA = Path(os.environ.get("DATROPOLIS_DATA") or
            Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "Datropolis")
IDLE = 300  # seconds without a sign of life from a browser tab before the server stops
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2", ".ogg": "audio/ogg",
        ".jpg": "image/jpeg"}
PAGES = {"/index.html", "/manual.html", "/lib/three.min.js", "/music.ogg"} | {
    f"/manual/{n}.jpg" for n in ("city", "alleys", "plane", "elion")} | {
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
    tmp.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    os.replace(tmp, DATA / name)


def change_settings(**values):
    with lock:
        write_data("settings.json", json.dumps(read_json("settings.json", {}) | values, ensure_ascii=False))


def valid_setting(key, value):
    if key == "people":
        return type(value) is int and 0 <= value <= 50
    if key == "recycle":  # 1 is no yes here
        return isinstance(value, bool)
    if key == "buildings":
        return type(value) is int and 24 <= value <= 200
    if key == "colors":  # only those the person changed
        return isinstance(value, dict) and all(
            (t in scanner.TYPES or t == "other") and isinstance(c, str) and re.fullmatch("#[0-9a-f]{6}", c)
            for t, c in value.items())
    return value in {"lang": ("de", "en"), "sort": ("size", "name"), "glow": (True, False), "music": (True, False),
                     "ruler": (True, False), "fog": (True, False), "blimp": (True, False), "hum": (True, False),
                     "daily": (True, False), "cloud": (True, False), "critters": (True, False), "tubes": (True, False),
                     "vehicle": ("plane", "capsule"), "mode": ("life", "analysis"),
                     "signs": ("all", "few", "none"), "harbour": (True, False), "helpers": (True, False)}.get(key, ())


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


def save_watches(watches):
    """Folders ELION watches: p path, max bytes, told whether he has already said that it is over the limit."""
    if not isinstance(watches, list) or not all(
            isinstance(w, dict) and isinstance(w.get("p"), str) and type(w.get("max")) is int and w["max"] > 0
            and isinstance(w.get("told"), bool) for w in watches):
        raise Refused("bad")
    with lock:
        write_data("watches.json", json.dumps([{f: w[f] for f in ("p", "max", "told")} for w in watches],
                                              ensure_ascii=False, indent=1))


def save_stops(stops):
    """Folders the tram stops at, as paths."""
    if not isinstance(stops, list) or len(stops) > 100 or not all(isinstance(p, str) and p for p in stops):
        raise Refused("bad")
    with lock:
        write_data("stops.json", json.dumps(stops, ensure_ascii=False, indent=1))


# ---------- Recycle Bin ----------
# Two steps: the first one measures and says what would happen, the second one only takes what the first one has shown.
shown, sweeping = {}, threading.Lock()  # shown: path -> (bytes, files) from the last look


def weigh(path, marked):
    """Drive, bytes and files of a path that may go into the Recycle Bin. Raises Refused or Blocked if it may not."""
    p = check(path)
    if p != path or p not in marked:
        raise Refused("unmarked")
    cloud = [v for k, v in os.environ.items() if k.upper().startswith("ONEDRIVE") and v]
    root = recycle.check(p, [read_json("settings.json", {})["root"], str(Path.home()), str(DATA), str(WEB.parent), sys.prefix, *cloud])
    return root, *recycle.measure(p)


def sweep(paths, really):
    """What happens to these entries of the cleanup list, as [{p, s bytes, k files, why it stays or null}]."""
    if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
        raise Refused("bad")
    if read_json("settings.json", {}).get("recycle") is not True:
        raise Refused("bin-locked")
    if job["running"] or twins["running"] or not sweeping.acquire(blocking=False):
        raise Refused("busy")
    try:
        marked, room, found = {m["p"] for m in read_json("marks.json", [])}, {}, []
        if not really:
            shown.clear()
        for path in dict.fromkeys(paths):
            entry = {"p": path, "s": 0, "k": 0, "why": None}
            found.append(entry)
            try:
                if really and path not in shown:
                    raise Refused("unmarked")
                root, entry["s"], entry["k"] = weigh(path, marked)
                if really:
                    if shown.pop(path) != (entry["s"], entry["k"]):
                        raise Refused("changed")
                    room.pop(root, None)  # ask again each time, others use the Recycle Bin too
                if root not in room:
                    room[root] = recycle.bin_room(root)
                need = entry["s"] + 4096 * entry["k"]  # files take whole blocks
                if need > room[root]:
                    raise Refused("bin-full")
                room[root] -= need
                if really:
                    recycle.put(path)
                else:
                    shown[path] = entry["s"], entry["k"]
            except (Refused, recycle.Blocked) as e:
                entry["why"] = str(e)
            except OSError:
                entry["why"] = "bin-failed"
        return found
    finally:
        sweeping.release()


# ---------- Files with the same content ----------
# The only place where contents are read, and only after a click on "Compare contents". They stay on this computer.
twins = {"running": False, "stop": False, "read": 0, "total": 0, "groups": [], "skipped": 0, "cloud": 0}
SAMPLE = 65536


def fingerprint(path, size, whole):
    """Of the whole file or of three samples of it. None if it changed since the scan, is in the cloud only or cannot be read."""
    try:
        before = os.stat(path)
        if getattr(before, "st_file_attributes", 0) & scanner.CLOUD_ONLY:  # opening it would download it
            twins["cloud"] += 1
            return None
        if before.st_size != size:
            return None
        h = hashlib.blake2b()
        with open(path, "rb", buffering=0) as f:
            if whole:
                while not twins["stop"] and (part := f.read(1 << 20)):
                    h.update(part)
                    twins["read"] += len(part)
            else:
                for at in (0, size // 2, max(0, size - SAMPLE)):
                    f.seek(at)
                    h.update(f.read(SAMPLE))
        after = os.stat(path)
        same = (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns)
        return h.digest() if same and not twins["stop"] else None
    except OSError:
        return None


def split(paths, size, whole):
    """Groups of at least two files with the same fingerprint. Two names of one and the same file count once."""
    found, seen = {}, set()
    for p in paths:
        if twins["stop"]:
            return []
        if not whole:
            try:
                st = os.stat(p)
            except OSError:
                twins["skipped"] += 1
                continue
            if st.st_ino and (st.st_dev, st.st_ino) in seen:
                continue
            seen.add((st.st_dev, st.st_ino))
        mark = fingerprint(p, size, whole)
        if mark is None:
            twins["skipped"] += not twins["stop"]
        else:
            found.setdefault(mark, []).append(p)
    return [g for g in found.values() if len(g) > 1]


def compare_files(groups):
    """groups: [[size, [path, ...]], ...]. Samples first, then whole files, the most wasted space first."""
    if not isinstance(groups, list) or not all(
            isinstance(g, list) and len(g) == 2 and type(g[0]) is int and g[0] > 0 and isinstance(g[1], list) for g in groups):
        raise Refused("bad")
    ready = []
    for size, paths in groups:
        inside = []
        for p in paths:
            try:
                inside.append(check(p))
            except Refused as e:
                if str(e) != "gone":
                    raise
        ready.append((size, inside))
    with lock:
        if twins["running"] or job["running"]:
            raise Refused("busy")
        twins.update(running=True, stop=False, read=0, total=0, groups=[], skipped=0, cloud=0)

    def work():
        try:
            alike = [(size, g) for size, paths in ready for g in split(paths, size, False)]
            alike.sort(key=lambda x: -x[0] * (len(x[1]) - 1))
            twins["total"] = sum(size * len(g) for size, g in alike)
            for size, g in alike:
                twins["groups"] += [[size, x] for x in split(g, size, True)]
        finally:
            twins["running"] = False

    threading.Thread(target=work, daemon=True).start()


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


def folders(path):
    """Subfolders for the tree in the side panel as [name, path], without a path the drives."""
    if not path:
        return [[d, d] for d in (os.listdrives() if os.name == "nt" else ["/"])]
    path = os.path.abspath(path)
    try:
        with os.scandir(scanner.long_path(path)) as entries:  # no links and junctions, a scan skips them too
            return [[e.name, os.path.join(path, e.name)] for e in entries
                    if e.is_dir(follow_symlinks=False) and not e.is_junction()]
    except OSError:
        raise Refused("denied")


# ---------- Drives for the harbour ----------
# Which drives exist is known to Windows without touching them. How full one is gets asked in a thread of its own, so a
# drive that sleeps or cannot be reached never holds up the city.
ships, quay = {}, threading.Lock()  # quay is only held for a moment, never while a drive is being asked
KINDS = {2: "usb", 3: "disk", 4: "net", 5: "disc", 6: "disk"}


def drive_kinds():
    if os.name != "nt":
        return {}
    kernel = ctypes.WinDLL("kernel32")
    mask, roots = kernel.GetLogicalDrives(), [f"{chr(65 + i)}:\\" for i in range(26)]
    kinds = {r: KINDS.get(kernel.GetDriveTypeW(ctypes.c_wchar_p(r))) for i, r in enumerate(roots) if mask >> i & 1}
    return {r: k for r, k in kinds.items() if k}


def ask_drive(root):
    """Name, used and free bytes. Raises OSError if there is no answer. Can take long."""
    kernel, name = ctypes.WinDLL("kernel32"), ctypes.create_unicode_buffer(261)
    kernel.SetThreadErrorMode(1, None)  # no message from Windows about an empty card reader
    disk = shutil.disk_usage(root)
    kernel.GetVolumeInformationW(ctypes.c_wchar_p(root), name, 261, None, None, None, None, 0)
    return name.value, disk.used, disk.free


def measure(root, ship):
    try:
        found = dict(zip(("name", "used", "free"), ask_drive(root)))
    except OSError:
        found = {"used": None, "free": None}
    # A network drive that has answered is left in peace until it is scanned, otherwise it could never fall asleep
    if found["used"] is None:
        wait = 4 if ship["kind"] in ("usb", "disc") else 300
    else:
        wait = float("inf") if ship["kind"] == "net" else 60
    with quay:
        ship.update(found, asking=False, again=time.monotonic() + wait)


def harbour():
    """All drives with what is known so far. Card readers and disc drives only count while something is inside."""
    kinds, threads = drive_kinds(), []
    with quay:
        for root in [r for r in ships if ships[r]["kind"] != kinds.get(r)]:
            del ships[root]
        for root, kind in kinds.items():
            ship = ships.setdefault(root, {"kind": kind, "name": "", "used": None, "free": None, "asking": False, "again": 0.0})
            if not ship["asking"] and time.monotonic() >= ship["again"]:
                ship["asking"] = True
                threads.append(threading.Thread(target=measure, args=(root, ship), daemon=True))
    for t in threads:
        t.start()
    end = time.monotonic() + 0.3  # most drives answer at once
    for t in threads:
        t.join(max(0, end - time.monotonic()))
    with quay:
        return [{"path": r} | {k: s[k] for k in ("kind", "name", "used", "free", "asking")} for r, s in sorted(ships.items())
                if s["used"] is not None or s["kind"] in ("disk", "net")]


# ---------- What the computer is doing ----------
cpu = {"at": 0.0, "idle": 0, "total": 0, "load": None}
net = {"at": 0.0, "seen": {}, "rate": None}
folk = {"at": 0.0, "seen": {}, "list": None}


def network(table):
    """Bytes received and sent so far per network adapter, from the table of GetIfTable2. Only real adapters, because
    Windows lists the same traffic again for its filters and virtual adapters."""
    row, seen = 1352, {}  # size of MIB_IF_ROW2, the rows start after 8 bytes
    for at in range(8, 8 + row * ctypes.c_uint32.from_address(table).value, row):
        if ctypes.c_ubyte.from_address(table + at + 1152).value & 1:  # HardwareInterface
            seen[ctypes.c_uint64.from_address(table + at).value] = [
                ctypes.c_uint64.from_address(table + at + n).value for n in (1208, 1280)]  # InOctets, OutOctets
    return seen


def traffic(seen, now):
    """Bytes per second in and out since the last look. An adapter that just appeared counts from the next look on."""
    span, old = now - net["at"], net["seen"]
    rate = [round(sum(max(0, seen[a][i] - old[a][i]) for a in seen if a in old) / span) for i in (0, 1)] if net["at"] else None
    net.update(at=now, seen=seen, rate=rate and {"in": rate[0], "out": rate[1]})


def processes(at):
    """Running programs from the list of NtQuerySystemInformation, as {(id, start): [name, memory, processor time]}. Memory
    is what the program has for itself, the number in the Task Manager. This only reads a list, no program is touched."""
    seen = {}
    while True:
        def number(offset, kind=ctypes.c_uint64):
            return kind.from_address(at + offset).value
        length, text = number(56, ctypes.c_uint16), number(64)
        name = ctypes.string_at(text, length).decode("utf-16-le", "replace") if text else ""
        if name.lower().endswith(".exe"):  # leaves out parts of Windows such as Registry
            seen[number(80), number(32)] = [name[:-4], number(8), number(40) + number(48)]
        step = number(0, ctypes.c_uint32)
        if not step:
            return seen
        at += step


def population(seen, now):
    """Programs by name with memory and processor load since the last look, biggest first. Several processes of one
    program count together."""
    span, old, programs = now - folk["at"], folk["seen"], {}
    for key, (name, ram, used) in seen.items():
        p = programs.setdefault(name.lower(), {"n": name, "ram": 0, "cpu": 0.0 if folk["at"] else None})
        p["ram"] += ram
        if folk["at"] and key in old:
            p["cpu"] += max(0, used - old[key][2]) / 1e5 / span / (os.cpu_count() or 1)  # 100 ns steps to percent
    for p in programs.values():
        if p["cpu"] is not None:
            p["cpu"] = round(min(100, p["cpu"]), 1)
    folk.update(at=now, seen=seen, list=sorted(programs.values(), key=lambda p: -p["ram"]))


def read_programs():
    """Looks at the running programs. Without an answer the city has no people."""
    size, needed = 1 << 19, ctypes.c_ulong()
    for _ in range(6):
        if ctypes.sizeof(ctypes.c_void_p) != 8:
            break  # the list looks different on 32 bit
        room = ctypes.create_string_buffer(size)
        status = ctypes.WinDLL("ntdll").NtQuerySystemInformation(5, room, ctypes.c_ulong(size), ctypes.byref(needed))
        if status == 0:
            return population(processes(ctypes.addressof(room)), time.monotonic())
        if status & 0xFFFFFFFF != 0xC0000004:  # anything but "too small"
            break
        size = max(size * 2, needed.value + (1 << 16))
    folk.update(at=0.0, seen={}, list=None)


def program_files(name):
    """Files behind the running programs of this name, the longest running first. Asks Windows only for the file name,
    which needs no special rights. Programs that Windows keeps to itself are missing."""
    kernel, files = ctypes.WinDLL("kernel32"), []
    kernel.OpenProcess.restype = ctypes.c_void_p
    for pid, start in sorted((k for k, p in folk["seen"].items() if p[0].lower() == name), key=lambda k: k[1]):
        handle = ctypes.c_void_p(kernel.OpenProcess(0x1000, False, ctypes.c_ulong(pid)))  # limited information, read only
        if not handle:
            continue
        try:
            born, other = ctypes.c_uint64(), [ctypes.c_uint64() for _ in range(3)]
            text, length = ctypes.create_unicode_buffer(32768), ctypes.c_ulong(32768)
            if (kernel.GetProcessTimes(handle, ctypes.byref(born), *map(ctypes.byref, other)) and born.value == start  # not a new one with the old number
                    and kernel.QueryFullProcessImageNameW(handle, 0, text, ctypes.byref(length)) and text.value not in files):
                files.append(text.value)
        finally:
            kernel.CloseHandle(handle)
    return files


def program(name):
    """Where a running program lies, how big its file is and since when it runs. None where Windows does not tell."""
    name = name.lower()
    starts = [start for (_, start), p in folk["seen"].items() if p[0].lower() == name]
    if not starts:
        raise Refused("ended")
    files, bytes_, show = program_files(name), None, False
    if files:
        try:
            bytes_ = os.path.getsize(files[0])
            with os.scandir(os.path.dirname(files[0])):  # Explorer cannot show a file in a locked folder
                show = True
        except OSError:
            pass
    return {"path": files[0] if files else None, "more": max(0, len(files) - 1), "size": bytes_, "show": show,
            "since": min(starts) // 10_000 - 11_644_473_600_000}  # 100 ns since 1601 to ms since 1970


def show_program(name):
    """Shows the file of a running program in Explorer. The page only sends the name, the path comes from Windows."""
    p = program(name)
    if not p["show"] or '"' in p["path"]:
        raise Refused("gone")
    subprocess.Popen(f'explorer.exe /select,"{p["path"]}"')
    return "revealed"


# ---------- Which program works with which file ----------
# files: program name -> [path, seconds since 1970], new: path of a file that arrived -> what the page gets to know about it
work = {"until": 0.0, "thread": None, "files": {}, "new": {}}
arrival = itertools.count(1)
QUIET = {"appdata", "programdata", "$recycle.bin", ".git"}  # something arrives here all the time
CHECKERS = {"msmpeng", "searchindexer", "searchprotocolhost"}  # they look into every new file, but did not bring it


def changes(data):
    """What the records of ReadDirectoryChangesW say about each path, newest first: whether it is there, whether it is
    new, and the former name if it got renamed. Paths are relative to the watched folder."""
    at, found, before = 0, {}, None
    while at + 12 <= len(data):
        step, action, length = (int.from_bytes(data[at + n:at + n + 4], "little") for n in (0, 4, 8))
        name = data[at + 12:at + 12 + length].decode("utf-16-le", "replace")
        was = found.pop(name, {"new": False, "old": None})
        if action == 5 and before:  # new name, the old one came right before
            was = {"new": before[1]["new"], "old": before[1]["old"] or before[0]}
        found[name] = {"there": action not in (2, 4), "new": action == 1 or action != 2 and was["new"], "old": was["old"]}
        before = (name, found[name]) if action == 4 else None
        if not step:
            break
        at += step
    return dict(reversed(found.items()))


def users(path):
    """Programs that have this file open right now as (id, start). The Restart Manager of Windows knows them, installers
    use it for the same question. It only answers, the file and the programs stay as they are."""
    class PROCESS(ctypes.Structure):  # RM_PROCESS_INFO
        _fields_ = [("pid", ctypes.c_uint32), ("start", ctypes.c_uint32 * 2), ("name", ctypes.c_wchar * 256),
                    ("service", ctypes.c_wchar * 64), ("rest", ctypes.c_uint32 * 4)]

    manager, session = ctypes.WinDLL("rstrtmgr"), ctypes.c_uint32()
    if manager.RmStartSession(ctypes.byref(session), 0, ctypes.create_unicode_buffer(33)):
        return []
    try:
        if manager.RmRegisterResources(session, 1, (ctypes.c_wchar_p * 1)(path), 0, None, 0, None):
            return []
        needed, count, why, found = ctypes.c_uint(), ctypes.c_uint(32), ctypes.c_uint32(), (PROCESS * 32)()
        if manager.RmGetList(session, ctypes.byref(needed), ctypes.byref(count), found, ctypes.byref(why)):
            return []
        return [(p.pid, p.start[0] | p.start[1] << 32) for p in found[:count.value]]
    finally:
        manager.RmEndSession(session)


def note_arrival(path, size, by, now, new=False, old=None):
    """Remembers a file that just arrived. A download keeps its program when it gets its final name."""
    files = work["new"]
    entry = files.pop(old, None) if old else None
    if entry:
        entry["by"] = entry["by"] or by
    elif new:
        entry = {"id": next(arrival), "by": by}
    elif entry := files.get(path):
        entry["by"] = by if by and not entry["by"] or now - entry["at"] / 1000 > 60 else entry["by"]
    else:
        return
    files.pop(path, None)
    files[path] = entry
    entry.update(at=round(now * 1000), size=size, gone=False,
                 type=scanner.EXTENSIONS.get(os.path.splitext(path)[1][1:].lower(), "other"))
    while len(files) > 200:
        del files[next(iter(files))]


def note_users(path, now, new=False, old=None):
    """Remembers for each program the last changed file it had open. A program that saves in an instant stays unknown, and
    so does one that only reads. Windows often reports a growing file only once it gets closed."""
    if os.path.normcase(path).startswith(os.path.normcase(str(DATA)) + os.sep):  # our own window
        return False
    try:
        st = os.stat(path)
    except OSError:
        return False
    if not stat.S_ISREG(st.st_mode) or getattr(st, "st_file_attributes", 0) & scanner.CLOUD_ONLY:
        return False
    names = [folk["seen"][key][0] for key in users(path) if key in folk["seen"] and key[0] != os.getpid()]
    for name in names:
        work["files"][name.lower()] = [path, now]
    note_arrival(path, st.st_size, next((n for n in names if n.lower() not in CHECKERS), ""), now, new, old)
    return True


def city_root():
    return job["root"] if job["running"] else read_json("settings.json", {}).get("root")


def watch_folder(root):
    """Listens to changes in the scanned folder while a page shows people. Windows reports names only."""
    class OVERLAPPED(ctypes.Structure):
        _fields_ = [("a", ctypes.c_void_p), ("b", ctypes.c_void_p), ("offset", ctypes.c_uint32 * 2), ("event", ctypes.c_void_p)]

    kernel, none = ctypes.WinDLL("kernel32"), ctypes.c_void_p(-1).value
    kernel.CreateFileW.restype = kernel.CreateEventW.restype = ctypes.c_void_p
    folder = kernel.CreateFileW(ctypes.c_wchar_p(scanner.long_path(root)), 1, 7, None, 3, 0x42000000, None)
    if folder in (None, none):
        return
    folder, event = ctypes.c_void_p(folder), ctypes.c_void_p(kernel.CreateEventW(None, True, False, None))
    room, got, asked = (ctypes.c_uint32 * 16384)(), ctypes.c_uint32(), {}  # 64 KB, more does not work over a network
    try:
        while True:
            wait = OVERLAPPED(event=event)
            if not kernel.ReadDirectoryChangesW(folder, room, ctypes.sizeof(room), True, 0x19, None, ctypes.byref(wait), None):
                return  # 0x19: names, size, last write
            on = True
            while kernel.WaitForSingleObject(event, 1000) == 0x102 and on:
                on = time.monotonic() < work["until"] and city_root() == root
            if not on:
                kernel.CancelIo(folder)
            # Windows writes into room until this returns
            if not kernel.GetOverlappedResult(folder, ctypes.byref(wait), ctypes.byref(got), True) or not on:
                return
            now, looks = time.monotonic(), 0
            asked = {p: t for p, t in asked.items() if now - t < 5}  # the same file again only after 5 seconds
            for name, c in changes(bytes(room)[:got.value]).items():
                path, entry = os.path.join(root, name), work["new"].get(os.path.join(root, name))
                if not c["there"]:
                    if entry:
                        entry.update(gone=True, at=round(time.time() * 1000))
                    continue
                parts = name.lower().split("\\")
                new, old = c["new"] and not QUIET & set(parts) and parts[0] != "windows", c["old"] and os.path.join(root, c["old"])
                if looks < 10 and (new or old or path not in asked or entry and not entry["by"]):
                    asked[path] = now
                    looks += note_users(path, time.time(), new, old)
                elif entry:  # still growing
                    try:
                        entry["size"] = os.path.getsize(path)
                    except OSError:
                        pass
            time.sleep(looks * 0.1)  # each look takes about 12 ms, so a busy drive costs next to nothing
            if time.monotonic() > work["until"] or city_root() != root:
                return
    finally:
        kernel.CloseHandle(folder)
        kernel.CloseHandle(event)


def watch():
    while time.monotonic() < work["until"]:
        root = city_root()
        try:
            if root:
                watch_folder(root)
        except (OSError, AttributeError, ctypes.ArgumentError):
            pass  # then the people just stroll
        time.sleep(1)


def arrivals():
    return [{"path": path} | entry for path, entry in list(work["new"].items())]


def with_files(people):
    """The people with the file each one had open within the last minute."""
    now = time.time()
    return [p | {"file": f[0], "at": round(f[1] * 1000)} if (f := work["files"].get(p["n"].lower())) and now - f[1] < 60 else p
            for p in people]


def vitals(files=False):
    """Processor load and network traffic since the last look, memory in use and the running programs, as Windows
    reports them. None where unknown. Of the network only the amounts are read, never what is sent or where it goes."""
    if os.name != "nt":
        return {"cpu": None, "ram": None, "net": None, "people": None, "new": []}

    class MEMORY(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
            (n, ctypes.c_uint64) for n in ("total", "free", "page", "page_free", "virtual", "virtual_free", "extended")]

    kernel = ctypes.WinDLL("kernel32")
    with lock:
        if time.monotonic() - cpu["at"] > 0.9:  # shorter spans are too rough, a second tab gets the same value
            idle, system, user = (ctypes.c_uint64() for _ in range(3))
            if kernel.GetSystemTimes(ctypes.byref(idle), ctypes.byref(system), ctypes.byref(user)):
                total = system.value + user.value  # the system time includes the idle time
                span = total - cpu["total"]
                load = round(100 * (1 - (idle.value - cpu["idle"]) / span)) if cpu["at"] and span > 0 else None
                cpu.update(at=time.monotonic(), idle=idle.value, total=total,
                           load=None if load is None else max(0, min(100, load)))
        load = cpu["load"]
        if time.monotonic() - net["at"] > 0.9:
            helper, table = ctypes.WinDLL("iphlpapi"), ctypes.c_void_p()
            if helper.GetIfTable2(ctypes.byref(table)):
                net.update(at=0.0, rate=None)
            else:
                try:
                    traffic(network(table.value), time.monotonic())
                finally:
                    helper.FreeMibTable(table)
        rate = net["rate"]
        if time.monotonic() - folk["at"] > 0.9:
            read_programs()
        people = folk["list"]
        if files:  # the folder is let go 10 seconds after the last question
            work["until"] = time.monotonic() + 10
            if not work["thread"] or not work["thread"].is_alive():
                work["thread"] = threading.Thread(target=watch, daemon=True)
                work["thread"].start()
    m = MEMORY(size=ctypes.sizeof(MEMORY))
    known = kernel.GlobalMemoryStatusEx(ctypes.byref(m))
    return {"cpu": load, "ram": {"used": m.total - m.free, "total": m.total} if known else None,
            "net": rate, "people": people and with_files(people), "new": arrivals()}


def last_scan():
    try:
        text = (DATA / "scan.js").read_text("utf-8")
        return json.loads(text[text.index("{"):text.rindex("}") + 1])
    except (OSError, ValueError):
        return None


# Older scans stay as packed copies next to scan.js: the last KEPT of every folder, KEPT_ALL together
KEPT, KEPT_ALL = 6, 24


def kept(root=None):
    """Copies of older scans as (time, file), newest first, of one folder or of all."""
    mark = "*" if root is None else hashlib.sha256(os.path.normcase(root).encode("utf-8", "surrogatepass")).hexdigest()[:16]
    found = [(int(f.name.split("-")[0]), f) for f in (DATA / "scans").glob(f"*-{mark}.gz") if f.name.split("-")[0].isdigit()]
    return sorted(found, reverse=True)


def keep(scan):
    """Puts a scan aside before the next one takes its place."""
    try:
        (DATA / "scans").mkdir(parents=True, exist_ok=True)
        mark = hashlib.sha256(os.path.normcase(scan["tree"]["n"]).encode("utf-8", "surrogatepass")).hexdigest()[:16]
        write_data(f"scans/{scan['time']}-{mark}.gz", gzip.compress(json.dumps(scan, separators=(",", ":")).encode(), 3))
        for _, f in kept(scan["tree"]["n"])[KEPT:] + kept()[KEPT_ALL:]:
            f.unlink(missing_ok=True)
    except OSError:
        pass  # a full disk must not cost the new scan


def older(root, at=None):
    """The scan of this folder from that time, without a time the last one, or None."""
    for t, f in kept(root):
        if at in (None, t):
            try:
                return json.loads(gzip.decompress(f.read_bytes()))
            except (OSError, ValueError, EOFError):
                if at:
                    break
    return None


def scan_times():
    """When the folder on show was scanned, newest first. The first one is the city itself."""
    now = last_scan()
    return [now["time"]] + [t for t, _ in kept(now["tree"]["n"]) if t < now["time"]] if now else []


def compare_with(at):
    """Compares the city with another older scan. Afterwards the page loads it again."""
    turn, now = job["turn"], last_scan()
    old = older(now["tree"]["n"], at) if now and type(at) is int and at < now["time"] else None
    if not old:
        raise Refused("noscan")
    scanner.forget(now["tree"])
    now["diff"] = {"since": old["time"]} | scanner.compare(old["tree"], now["tree"])
    text = "window.SCAN=" + json.dumps(now, separators=(",", ":")) + ";\n"
    with lock:
        if job["running"] or job["turn"] != turn:
            raise Refused("busy")
        write_data("scan.js", text)


job = {"turn": 0, "running": False, "root": "", "error": "", "scan": None}


def start_scan(path):
    path = str(path).strip().strip('"')
    if len(path) == 2 and path[1] == ":":
        path += "\\"
    path = os.path.abspath(path)
    if not os.path.isdir(path):
        raise Refused("nofolder")
    with lock:
        if job["running"] or sweeping.locked():
            raise Refused("busy")
        twins.update(stop=True, groups=[])
        with quay:
            if path in ships:  # it is awake now
                ships[path]["again"] = 0.0
        job.update(turn=job["turn"] + 1, running=True, root=path, error="", scan=scanner.Scan(path))

    def work(scan):
        try:
            if not scan.run():
                job["error"] = "cancelled"
            elif scan.tree.denied:
                job["error"] = "denied"
            else:
                old = last_scan()
                if old:
                    keep(old)
                if not old or os.path.normcase(old["tree"]["n"]) != os.path.normcase(path):
                    old = older(path)
                write_data("scan.js", "window.SCAN=" + scan.dump(old) + ";\n")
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
                   "music": saved.get("music", False), "sort": saved.get("sort"), "colors": saved.get("colors", {}),
                   "people": saved.get("people", 20), "ruler": saved.get("ruler", True), "fog": saved.get("fog", True),
                   "blimp": saved.get("blimp", True), "hum": saved.get("hum", False), "daily": saved.get("daily", False),
                   "vehicle": saved.get("vehicle"), "mode": saved.get("mode"), "signs": saved.get("signs"), "buildings": saved.get("buildings", 48),
                   "cloud": saved.get("cloud", True), "critters": saved.get("critters", True), "tubes": saved.get("tubes", True),
                   "harbour": saved.get("harbour", True), "helpers": saved.get("helpers", True),
                   "recycle": saved.get("recycle", False),
                   "menu": in_start_menu(saved),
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
        if self.path == "/vitals":
            return vitals(d.get("files") is True)
        if self.path == "/program":
            return show_program(d["name"]) if d.get("reveal") else program(d["name"])
        if self.path == "/open":
            return open_path(d["path"], bool(d.get("reveal")))
        if self.path == "/marks":
            return read_json("marks.json", [])
        if self.path == "/marks/save":
            return save_marks(d["marks"]) or "ok"
        if self.path in ("/recycle/look", "/recycle"):
            return sweep(d["paths"], self.path == "/recycle")
        if self.path == "/drives":
            return harbour()
        if self.path == "/watches":
            return read_json("watches.json", [])
        if self.path == "/watches/save":
            return save_watches(d["watches"]) or "ok"
        if self.path == "/stops":
            return read_json("stops.json", [])
        if self.path == "/stops/save":
            return save_stops(d["stops"]) or "ok"
        if self.path == "/scans":
            return scan_times()
        if self.path == "/compare":
            return compare_with(d["time"]) or "ok"
        if self.path == "/twins":
            return compare_files(d["groups"]) or "ok"
        if self.path == "/twins/status":
            return {k: twins[k] for k in ("running", "read", "total", "groups", "skipped", "cloud")}
        if self.path == "/twins/stop":
            twins["stop"] = True
            return "ok"
        if self.path == "/settings":
            if not d or not all(valid_setting(k, v) for k, v in d.items()):
                raise Refused("bad")
            return change_settings(**d) or "ok"
        if self.path == "/startmenu":
            add_to_start_menu()
            return "ok"
        if self.path == "/folders":
            return folders(d.get("path"))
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
    return os.name != "nt" or bool(saved.get("menuId")) and saved.get("menu") == own_start()[1] and start_menu().is_file()


def add_to_start_menu(target=None, name=None):
    """Only when the user asks for it. A shortcut with the identity of the window gives the taskbar the right icon and
    start command, otherwise Windows pins Edge."""
    name = name or identity["id"]
    if not name:
        raise Refused("shortcut")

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
        call(store, 6, ctypes.pointer(key), ctypes.pointer(VALUE(31, (0, 0, 0), name, None)))
        call(store, 7)
        call(link, 0, ctypes.pointer(guid("{0000010B-0000-0000-C000-000000000046}")), ctypes.pointer(file))
        call(file, 6, text(str(target or start_menu())), ctypes.c_int(1))
    finally:
        for obj in (file, store, link):
            if obj:
                call(obj, 2)
        ole.CoUninitialize()
    if not target:
        change_settings(menu=arguments, menuId=name)


identity = {"id": None}


def read_identity(pid):
    """Edge gives its app windows an identity for the taskbar. Our shortcut takes over exactly this one, so the pinned
    icon and the window belong together from the start. The window itself stays untouched."""
    from ctypes import wintypes as w

    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]

    class KEYNAME(ctypes.Structure):
        _fields_ = [("fmt", GUID), ("pid", w.DWORD)]

    class VALUE(ctypes.Structure):
        _fields_ = [("vt", w.USHORT), ("r", w.USHORT * 3), ("text", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]

    ole, shell, user = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32"), ctypes.WinDLL("user32")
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
            value = VALUE()
            ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(table[5])(
                store, ctypes.byref(KEYNAME(fmt, 5)), ctypes.byref(value))
            text = value.text if value.vt == 31 else None
            ole.PropVariantClear(ctypes.byref(value))
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(store)  # Release
            if text:
                return text
    finally:
        ole.CoUninitialize()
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
        if window and window.poll() is None:
            try:
                identity["id"] = read_identity(window.pid) or identity["id"]
            except (OSError, AttributeError, ctypes.ArgumentError):
                pass  # then the Start menu entry has to wait
            continue
        if job["running"] or sweeping.locked():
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
