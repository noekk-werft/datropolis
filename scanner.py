"""Reads a folder tree for Datropolis: names, sizes and modification dates, never file contents."""
import os
import time

SINGLE = 300  # per folder this many files are listed one by one, smaller ones are grouped by type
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


class Cancelled(Exception):
    pass


def long_path(path):
    """Windows prefix for paths beyond 260 characters."""
    if os.name != "nt" or path.startswith("\\\\?\\"):
        return path
    return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path


def scan(root, progress=lambda files: None, cancelled=lambda: False):
    """Returns (tree, stats). Tree node: n name, s bytes, a age in days, t type, c children (folders only),
    k/rest for grouped files, x if the folder could not be read."""
    now = time.time()
    stats = dict.fromkeys(("files", "folders", "bytes", "denied", "links", "cloud", "cloudBytes"), 0)

    def age(mtime):
        return max(0, int((now - mtime) // 86400))

    tree = {"n": root, "a": 0, "c": []}
    stack = [(long_path(root), tree)]
    while stack:
        if cancelled():
            raise Cancelled
        path, node = stack.pop()
        files = []
        try:
            with os.scandir(path) as entries:
                for e in entries:
                    try:
                        # Never follow links and junctions, they can loop
                        if e.is_symlink() or e.is_junction():
                            stats["links"] += 1
                            continue
                        st = e.stat(follow_symlinks=False)
                        if e.is_dir(follow_symlinks=False):
                            child = {"n": e.name, "a": age(st.st_mtime), "c": []}
                            node["c"].append(child)
                            stack.append((e.path, child))
                            stats["folders"] += 1
                            continue
                    except OSError:
                        stats["denied"] += 1
                        continue
                    size = st.st_size
                    if getattr(st, "st_file_attributes", 0) & CLOUD_ONLY:
                        stats["cloud"] += 1
                        stats["cloudBytes"] += size
                        size = 0  # lives in the cloud only, takes no space here
                    kind = EXTENSIONS.get(os.path.splitext(e.name)[1][1:].lower(), "other")
                    files.append({"n": e.name, "s": size, "a": age(st.st_mtime), "t": kind})
                    stats["files"] += 1
                    stats["bytes"] += size
        except OSError:
            stats["denied"] += 1
            node["x"] = 1
        progress(stats["files"])
        files.sort(key=lambda f: -f["s"])
        groups = {}
        for f in files[SINGLE:]:
            g = groups.setdefault(f["t"], {"n": "", "s": 0, "a": f["a"], "t": f["t"], "k": 0, "rest": 1})
            g["s"] += f["s"]
            g["a"] = min(g["a"], f["a"])
            g["k"] += 1
        node["c"] += files[:SINGLE] + list(groups.values())
    return tree, stats
