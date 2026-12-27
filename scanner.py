"""Reads a folder tree for Datropolis: names, sizes and modification dates, never file contents.

Several threads read folders at the same time, because most of the time is spent waiting for the disk or the network.
Every finished folder adds its totals to all folders above it, so a half finished scan can already be shown.
"""
import json
import os
import queue
import threading
import time

SINGLE = 300  # per folder this many files are listed one by one, smaller ones are grouped by type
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


class Folder:
    __slots__ = ("name", "own_age", "parent", "dirs", "files", "size", "count", "types", "age", "denied")

    def __init__(self, name, own_age, parent):
        self.name, self.own_age, self.parent = name, own_age, parent
        self.dirs, self.files = [], []  # files: ready-made nodes, biggest first
        self.size = self.count = 0
        self.types, self.age, self.denied = {}, None, False

    def node(self, depth=None):
        """Node for the page: n name, s bytes, a age in days, t type, c children (folders only), k/rest grouped files.
        With a depth, folders further down come without children but with their totals (part)."""
        if depth is None:
            return {"n": self.name, "a": self.own_age, "c": [d.node() for d in self.dirs] + self.files}
        kids = [d.node(depth - 1) for d in list(self.dirs)] + self.files if depth > 0 else []
        return {"n": self.name, "a": self.own_age if self.age is None else self.age, "s": self.size, "k": self.count,
                "by": dict(self.types), "part": 1, "c": kids}


class Scan:
    def __init__(self, root):
        self.now = time.time()
        self.stats = dict.fromkeys(("files", "folders", "bytes", "denied", "links", "cloud", "cloudBytes"), 0)
        self.tree = Folder(root, 0, None)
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
                    except OSError:
                        n["denied"] += 1
                        continue
                    size = st.st_size
                    if getattr(st, "st_file_attributes", 0) & CLOUD_ONLY:
                        n["cloud"] += 1
                        n["cloudBytes"] += size
                        size = 0  # lives in the cloud only, takes no space here
                    kind = EXTENSIONS.get(os.path.splitext(e.name)[1][1:].lower(), "other")
                    files.append({"n": e.name, "s": size, "a": self.days(st.st_mtime), "t": kind})
        except OSError:
            n["denied"] += 1
            folder.denied = True
        types, age = {}, None
        for f in files:
            types[f["t"]] = types.get(f["t"], 0) + f["s"]
            age = f["a"] if age is None or f["a"] < age else age
        total = sum(types.values())
        n["files"], n["bytes"], n["folders"] = len(files), total, len(dirs)
        count = len(files)
        files.sort(key=lambda f: -f["s"])
        groups = {}
        for f in files[SINGLE:]:
            g = groups.setdefault(f["t"], {"n": "", "s": 0, "a": f["a"], "t": f["t"], "k": 0, "rest": 1})
            g["s"] += f["s"]
            g["a"] = min(g["a"], f["a"])
            g["k"] += 1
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

    def dump(self):
        return json.dumps({"time": int(self.now * 1000), "stats": self.stats, "tree": self.tree.node()},
                          separators=(",", ":"))
