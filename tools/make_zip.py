"""Packs Datropolis with the signed files of the installed Python into one ZIP. Nothing gets compiled into a new exe.

python tools/make_zip.py   ->  release/Datropolis-1.3.0.zip
"""
import hashlib
import py_compile
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

VERSION = "1.3.0"
HOME = Path(__file__).resolve().parent.parent
PYTHON = Path(sys.base_prefix)
TAG = f"python{sys.version_info[0]}{sys.version_info[1]}"
CORE = ["pythonw.exe", f"{TAG}.dll", "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll"]
PARTS = ["_ctypes.pyd", "_socket.pyd", "select.pyd", "_queue.pyd", "unicodedata.pyd", "libffi-8.dll"]
SKIP = {"test", "idlelib", "tkinter", "turtledemo", "ensurepip", "site-packages", "__pycache__", "lib2to3", "venv",
        "pydoc_data", "_pyrepl", "unittest"}
START = '@echo off\r\nstart "" "%~dp0python\\pythonw.exe" "%~dp0app\\datropolis.py" %*\r\n'
CHECK = """
import sys
sys.path[:] = sys.argv[1:4]
import datropolis, recycle, scanner, winreg, ctypes.wintypes, socket
"127.0.0.1".encode("idna"), datropolis.secrets.token_urlsafe(8), socket.socket().close()
print("complete with", datropolis.scanner.__name__, "and", datropolis.__name__)
"""


def library(target):
    lib = PYTHON / "Lib"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z, tempfile.TemporaryDirectory() as tmp:
        for p in sorted(lib.rglob("*.py")):
            rel = p.relative_to(lib)
            if SKIP & set(rel.parts):
                continue
            out = py_compile.compile(str(p), str(Path(tmp) / "x.pyc"), dfile=rel.as_posix(), doraise=True)
            z.write(out, rel.with_suffix(".pyc").as_posix())


def main():
    release = HOME / "release"
    release.mkdir(exist_ok=True)
    target = release / f"Datropolis-{VERSION}.zip"
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp) / f"{TAG}.zip"
        library(lib)
        only = Path(tmp) / "parts"  # the program has to run with nothing but the packed files
        only.mkdir()
        for name in PARTS:
            shutil.copy(PYTHON / "DLLs" / name, only)
        subprocess.run([sys.executable, "-I", "-S", "-c", CHECK, str(lib), str(only), str(HOME)], check=True)
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            top = "Datropolis/"
            z.writestr(top + "Datropolis.cmd", START)
            for name in ("README.md", "README.de.md", "LICENSE"):
                z.write(HOME / name, top + name)
            for name in ("datropolis.py", "recycle.py", "scanner.py"):
                z.write(HOME / name, top + "app/" + name)
            z.write(HOME / "tools" / "icon.ico", top + "app/icon.ico")
            for p in sorted((HOME / "web").rglob("*")):
                if p.is_file():
                    z.write(p, top + "app/" + p.relative_to(HOME).as_posix())
            for name in CORE:
                z.write(PYTHON / name, top + "python/" + name)
            for name in PARTS:
                z.write(PYTHON / "DLLs" / name, top + "python/" + name)
            z.write(PYTHON / "LICENSE.txt", top + "python/LICENSE.txt")
            z.write(lib, top + f"python/{TAG}.zip")
            z.writestr(top + f"python/{TAG}._pth", f"{TAG}.zip\n.\n..\\app\n")
    print(target.name, target.stat().st_size, "bytes")
    print("SHA-256", hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
