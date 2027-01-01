"""Reads a folder tree for Datropolis: names, sizes and modification dates, never file contents.

Several threads read folders at the same time, because most of the time is spent waiting for the disk or the network.
Every finished folder adds its totals to all folders above it, so a half finished scan can already be shown.
"""
import json
import os
import queue
import shutil
import threading
import time

SINGLE = 300  # per folder this many files get their own entry, smaller ones are grouped by type
GONE = 200  # this many of the things that disappeared since the last scan are listed
MISSED = 1000  # this many paths that could not be read are listed
WORKERS = 8
CLOUD_ONLY = 0x1000 | 0x40000 | 0x400000  # OFFLINE, RECALL_ON_OPEN, RECALL_ON_DATA_ACCESS

TYPES = {
    "video": "mp4 mov avi mkv wmv m4v mpg mpeg webm flv mts m2ts vob ts 3gp",
    "image": "jpg jpeg png gif bmp tif tiff heic webp svg cr2 cr3 nef arw dng raw psd ico ai eps xcf",
    "doc": "pdf doc docx docm dot dotx xls xlsx xlsm xlsb xlt csv ppt pptx pps ppsx odt ods odp rtf txt md "
           "one onepkg epub mobi html htm xml json msg eml vsd vsdx mpp tex log",
    "music": "mp3 flac wav m4a aac ogg wma opus mid aiff",
    "app": "exe dll msi msix py js ts css java cs cpp c h vb vbs bas ps1 bat cmd sh jar apk sys bin pak "
           "accdb accde mdb mde sql ipynb",
    "archive": "zip 7z rar tar gz bz2 xz iso img vhd vhdx vmdk bak cab tgz pst ost",
}
EXTENSIONS = {e: t for t, es in reversed(TYPES.items()) for e in es.split()}


def long_path(path):
    """Windows prefix for paths beyond 260 characters."""
    if os.name != "nt" or path.startswith("\\\\?\\"):
        return path
    return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path


def plain_path(path):
    """The path without the prefix of long_path."""
    return "\\\\" + path[8:] if path.startswith("\\\\?\\UNC\\") else path.removeprefix("\\\\?\\")


def extensions(node, found):
    """Counts the files below a node by extension. Returns whether every file is known by name."""
    known = True
    for f in node["c"]:
        if "c" in f:
            known &= extensions(f, found)
        elif f.get("rest") and "f" not in f:
            known = False
        else:
            for name in [x[0] for x in f["f"]] if f.get("rest") else [f["n"]]:
                if ext := os.path.splitext(name)[1][1:].lower():
                    found[ext] = found.get(ext, 0) + 1
    return known


def forget(node):
    """Takes the marks of an earlier comparison out of a tree again."""
    for k in ("g", "w", "was"):
        node.pop(k, None)
    for f in node.get("c", ()):
        forget(f)


def compare(old, new):
    """Marks in the tree of a new scan what changed since the old one of the same folder: g bytes gained or lost, w it is
    new, was the bytes a folder had when it could still be read. Returns what is gone as [names from the root on, bytes,
    type], biggest first, with number and bytes of all, and ext: extensions that the old scan did not have, with the number
    of files (None if the old scan does not know all names). Only what both scans could read counts."""
    gone, sums, seen, fresh = [], [0, 0], {}, {}
    names_known = extensions(old, seen)

    def total(node):
        return sum(map(total, node["c"])) if "c" in node else node["s"]

    def files(node):
        """Sizes and types by name, and whether every file is known by name. Older scans did not keep all of them."""
        found, all_known = {}, True
        for f in node["c"]:
            if "c" in f:
                continue
            if not f.get("rest"):
                found[f["n"]] = (f["s"], f["t"])
            elif "f" in f:
                found.update((x[0], (x[1], f["t"])) for x in f["f"])
            else:
                all_known = False
        return found, all_known

    def lost(way, size, kind):
        gone.append([way, size, kind])
        sums[0] += 1
        sums[1] += size
        if len(gone) > 10 * GONE:
            gone.sort(key=lambda x: -x[1])
            del gone[GONE:]

    def walk(old, new, way):
        """Bytes before and now."""
        if old.get("no") or new.get("no"):  # not readable this time or last time, that says nothing
            now = total(new)
            if new.get("no") and (was := old.get("was", 0) if old.get("no") else total(old)):
                new["was"] = was
            return now, now
        unsure = {*old.get("miss", ()), *new.get("miss", ())}  # entries that could not be read in one of the scans
        extensions({"c": [f for f in new["c"] if "c" not in f and f["n"] not in unsure]}, fresh)
        had, all_known = files(old)
        has = files(new)[0]
        before = sum(f["s"] for f in old["c"] if "c" not in f)
        now = sum(f["s"] for f in new["c"] if "c" not in f)
        for f in new["c"]:
            if "c" in f:
                continue
            gain = 0
            for name, size in [(x[0], x[1]) for x in f["f"]] if f.get("rest") else [(f["n"], f["s"])]:
                if name in had:
                    gain += size - had[name][0]
                elif all_known and name not in unsure:
                    gain += size
                    if not f.get("rest"):
                        f["w"] = 1
            if gain:
                f["g"] = gain
        for name in had.keys() - has.keys() - unsure:
            lost(way + [name], *had[name])
        dirs = {d["n"]: d for d in old["c"] if "c" in d}
        for d in new["c"]:
            if "c" not in d:
                continue
            if d["n"] in dirs:
                b, n = walk(dirs.pop(d["n"]), d, way + [d["n"]])
            elif d["n"] in unsure:
                b = n = total(d)
            else:
                b, n = 0, total(d)
                d["w"] = 1
                extensions(d, fresh)
            before, now = before + b, now + n
        for name, d in dirs.items():
            if name in unsure:
                continue
            size = total(d)
            before += size
            lost(way + [name], size, "")
        if now != before:
            new["g"] = now - before
        return before, now

    walk(old, new, [])
    ext = sorted(([e, n] for e, n in fresh.items() if e not in seen), key=lambda x: (-x[1], x[0]))[:GONE]
    return {"gone": sorted(gone, key=lambda x: -x[1])[:GONE], "count": sums[0], "bytes": sums[1],
            "ext": ext if names_known else None}


class Folder:
    __slots__ = ("name", "own_age", "parent", "dirs", "files", "size", "count", "types", "age", "denied", "missed")

    def __init__(self, name, own_age, parent):
        self.name, self.own_age, self.parent = name, own_age, parent
        self.dirs, self.files = [], []  # files: ready-made nodes, biggest first
        self.size = self.count = 0
        self.types, self.age, self.denied, self.missed = {}, None, False, []

    def node(self, depth=None):
        """Node for the page: n name, s bytes, a age in days, t type, c children (folders only), o bytes in the cloud only,
        k/rest grouped files, f those files as [name, bytes, age, bytes in the cloud], no: not or only partly readable,
        miss names of single entries that could not be read.
        With a depth, folders further down come without children but with their totals (part)."""
        if depth is None:
            return {"n": self.name, "a": self.own_age, "c": [d.node() for d in self.dirs] + self.files} | (
                {"no": 1} if self.denied else {}) | ({"miss": self.missed} if self.missed else {})
        kids = [d.node(depth - 1) for d in list(self.dirs)] + [
            {k: v for k, v in f.items() if k != "f"} if "f" in f else f for f in self.files] if depth > 0 else []
        return {"n": self.name, "a": self.own_age if self.age is None else self.age, "s": self.size, "k": self.count,
                "by": dict(self.types), "part": 1, "c": kids}


class Scan:
    def __init__(self, root):
        self.now = time.time()
        self.stats = dict.fromkeys(("files", "folders", "bytes", "denied", "links", "cloud", "cloudBytes"), 0)
        if os.path.dirname(root) == root:  # a whole drive
            try:
                disk = shutil.disk_usage(root)
                self.stats.update(free=disk.free, used=disk.used)
            except OSError:
                pass
        self.tree = Folder(root, 0, None)
        self.missed = []  # what could not be read as [path, reason, whether a part of it was]
        self.cancelled = False
        self.lock = threading.Lock()
        self.todo = queue.LifoQueue()
        self.todo.put((long_path(root), self.tree))
        self.error = None

    def run(self):
        """Blocks until everything is read. Returns False if cancelled."""
        threads = [threading.Thread(target=self.work, daemon=True) for _ in range(WORKERS)]
        for t in threads:
            t.start()
        self.todo.join()
        for _ in threads:
            self.todo.put(None)
        for t in threads:
            t.join()
        if self.error:
            raise self.error
        return not self.cancelled

    def work(self):
        while (item := self.todo.get()) is not None:
            try:
                if not self.cancelled:
                    self.read(*item)
            except Exception as e:  # never leave run() waiting
                self.error, self.cancelled = e, True
            finally:
                self.todo.task_done()

    def miss(self, path, error, partly=False):
        """Keeps a path for the log of the scan. The reasons are message codes that the page translates."""
        why = ("denied" if isinstance(error, PermissionError) else "vanished" if isinstance(error, FileNotFoundError)
               else f"failed:{error.strerror or type(error).__name__}")
        with self.lock:
            if len(self.missed) < MISSED:
                self.missed.append([plain_path(path), why, partly])

    def days(self, mtime):
        return max(0, int((self.now - mtime) // 86400))

    def read(self, path, folder):
        files, dirs = [], []
        n = dict.fromkeys(self.stats, 0)
        try:
            with os.scandir(path) as entries:
                for e in entries:
                    try:
                        # Never follow links and junctions, they can loop
                        if e.is_symlink() or e.is_junction():
                            n["links"] += 1
                            continue
                        st = e.stat(follow_symlinks=False)
                        if e.is_dir(follow_symlinks=False):
                            dirs.append((e.path, Folder(e.name, self.days(st.st_mtime), folder)))
                            continue
                    except OSError as x:
                        n["denied"] += 1
                        folder.missed.append(e.name)
                        self.miss(e.path, x)
                        continue
                    size, cloud = st.st_size, 0
                    if getattr(st, "st_file_attributes", 0) & CLOUD_ONLY:
                        n["cloud"] += 1
                        n["cloudBytes"] += size
                        size, cloud = 0, size  # lives in the cloud only, takes no space here
                    kind = EXTENSIONS.get(os.path.splitext(e.name)[1][1:].lower(), "other")
                    files.append({"n": e.name, "s": size, "a": self.days(st.st_mtime), "t": kind} | ({"o": cloud} if cloud else {}))
        except OSError as x:
            n["denied"] += 1
            folder.denied = True
            self.miss(path, x, bool(files or dirs))
        types, age = {}, None
        for f in files:
            types[f["t"]] = types.get(f["t"], 0) + f["s"]
            age = f["a"] if age is None or f["a"] < age else age
        total = sum(types.values())
        n["files"], n["bytes"], n["folders"] = len(files), total, len(dirs)
        count = len(files)
        files.sort(key=lambda f: -f["s"] - f.get("o", 0))
        groups = {}
        for f in files[SINGLE:]:
            g = groups.setdefault(f["t"], {"n": "", "s": 0, "a": f["a"], "t": f["t"], "k": 0, "rest": 1, "f": []})
            g["s"] += f["s"]
            g["a"] = min(g["a"], f["a"])
            g["k"] += 1
            g["f"].append([f["n"], f["s"], f["a"]] + ([f["o"]] if "o" in f else []))
            if "o" in f:
                g["o"] = g.get("o", 0) + f["o"]
        folder.files = files[:SINGLE] + list(groups.values())
        folder.dirs = [d for _, d in dirs]
        with self.lock:
            for k, v in n.items():
                self.stats[k] += v
            up = folder
            while up and count:
                up.size += total
                up.count += count
                up.age = age if up.age is None else min(up.age, age)
                for t, s in types.items():
                    up.types[t] = up.types.get(t, 0) + s
                up = up.parent
        for d in dirs:
            self.todo.put(d)

    def find(self, names):
        """Folder reached from the root by these names, or None."""
        folder = self.tree
        for name in names:
            folder = next((d for d in folder.dirs if d.name == name), None)
            if folder is None:
                return None
        return folder

    def dump(self, old=None):
        """The scan as text for the page. With the last scan of the same folder it also says what changed since."""
        scan = {"time": int(self.now * 1000), "stats": self.stats, "missed": sorted(self.missed), "tree": self.tree.node()}
        if old and os.path.normcase(old["tree"]["n"]) == os.path.normcase(scan["tree"]["n"]):
            scan["diff"] = {"since": old["time"]} | compare(old["tree"], scan["tree"])
        return json.dumps(scan, separators=(",", ":"))
