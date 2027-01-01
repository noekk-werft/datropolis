"""Puts files and folders into the Windows Recycle Bin, or leaves them alone. There is no other way out.

Windows deletes for good without asking when there is no Recycle Bin (network, USB stick), when it is switched off and when
something does not fit into it. That is why everything is checked here first. If Windows still says that it would delete for
good, it is stopped at the last moment (before). It does not say so for things that are too big, so bin_room has to be right.
"""
import ctypes
import os
import re
import shutil
import stat

from scanner import CLOUD_ONLY, long_path

E_ABORT = ctypes.c_int32(0x80004004).value
NEEDED = re.compile(  # the same rules as schutz() in web/index.html
    r"[a-z]:\\((pagefile|hiberfil|swapfile)\.sys|"
    r"(windows|program files( \(x86\))?|programdata|recovery|boot|efi|system volume information|bootmgr|\$winreagent|\$recycle\.bin)(\\.*)?|"
    r"users(\\[^\\]+)?|users\\[^\\]+\\(appdata|ntuser).*)", re.S)


class Blocked(Exception):
    """Carries a message code that the page translates."""


def bin_room(root):
    """Bytes that still fit into the Recycle Bin of a drive without pushing out what lies in it. Blocked if there is none."""
    import winreg
    kernel, shell = ctypes.WinDLL("kernel32"), ctypes.WinDLL("shell32")
    kind = kernel.GetDriveTypeW(ctypes.c_wchar_p(root))
    if kind != 3:
        raise Blocked({4: "bin-net", 2: "bin-usb"}.get(kind, "bin-none"))

    def value(hive, key, name):
        try:
            with winreg.OpenKey(hive, key) as k:
                found = winreg.QueryValueEx(k, name)[0]
                return found if isinstance(found, int) else None
        except FileNotFoundError:
            return None

    policy = r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer"
    name = ctypes.create_unicode_buffer(60)
    if not kernel.GetVolumeNameForVolumeMountPointW(ctypes.c_wchar_p(root), name, 60):
        raise Blocked("bin-none")
    volume = r"Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket\Volume" + "\\" + name.value[10:].strip("\\?")
    if (any(value(h, policy, "NoRecycleFiles") for h in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE))
            or value(winreg.HKEY_CURRENT_USER, volume, "NukeOnDelete")):
        raise Blocked("bin-off")
    if (most := value(winreg.HKEY_CURRENT_USER, volume, "MaxCapacity")) is None:  # size unknown, so do not risk it
        raise Blocked("bin-none")
    room = most << 20
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        if (percent := value(hive, policy, "RecycleBinSize")) is not None:
            room = min(room, shutil.disk_usage(root).total * percent // 100)

    class INFO(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("bytes", ctypes.c_int64), ("count", ctypes.c_int64)]

    info = INFO(ctypes.sizeof(INFO))
    if shell.SHQueryRecycleBinW(ctypes.c_wchar_p(root), ctypes.byref(info)):
        if os.path.exists(root + "$Recycle.Bin"):
            raise Blocked("bin-none")
        info.bytes = 0  # nothing was ever deleted on this drive
    return room - info.bytes


def measure(path):
    """Bytes and number of files as they are right now. Blocked if something in it cannot be read or is in the cloud only."""
    size = count = 0
    todo = [long_path(path)]
    try:
        while todo:
            p = todo.pop()
            st = os.lstat(p)
            if getattr(st, "st_file_attributes", 0) & CLOUD_ONLY:
                raise Blocked("cloud")
            if stat.S_ISDIR(st.st_mode) and not os.path.isjunction(p):
                with os.scandir(p) as entries:
                    todo += [e.path for e in entries]
            else:
                size, count = size + st.st_size, count + 1
    except FileNotFoundError:
        raise Blocked("gone")
    except OSError:
        raise Blocked("denied")
    return size, count


def check(path, keep):
    """Everything that can be said about a path before Windows is asked. keep: folders that must stay. Returns its drive."""
    drive = os.path.splitdrive(path)[0]
    if path.startswith("\\\\"):
        raise Blocked("bin-net")
    # Windows drops dots and spaces at the end of a name and would then take something else
    if len(drive) != 2 or path != os.path.abspath(path) or any(n != n.rstrip(". ") for n in path[3:].split("\\")):
        raise Blocked("name")
    if len(path) > 259:
        raise Blocked("long")
    low = os.path.normcase(path)
    if len(path) < 4 or NEEDED.fullmatch(low) or any((os.path.normcase(k) + "\\").startswith(low + "\\") for k in keep):
        raise Blocked("needed")
    root = drive + "\\"
    kind = ctypes.WinDLL("kernel32").GetDriveTypeW(ctypes.c_wchar_p(root))
    if kind == 4:  # do not wake it up only to refuse
        raise Blocked("bin-net")
    if not os.path.lexists(path):
        raise Blocked("gone")
    if os.path.normcase(os.path.realpath(path)) != low:  # a link, or a way through one
        raise Blocked("link")
    return root


def put(path):
    """One file or folder into the Recycle Bin. Raises Blocked if it did not get there."""
    from ctypes import wintypes as w
    ole, shell = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32")
    P, U, H, S = ctypes.c_void_p, w.DWORD, ctypes.c_long, ctypes.c_wchar_p

    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]

    def guid(text):
        g = GUID()
        ole.CLSIDFromString(S(text), ctypes.byref(g))
        return g

    def call(obj, index, *args):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(P))).contents
        return ctypes.WINFUNCTYPE(H, P, *[type(a) for a in args])(table[index])(obj, *args)

    seen = {"stopped": False, "binned": False}

    def before(this, flags, item):
        """Without this flag (TSF_DELETE_RECYCLE_IF_POSSIBLE) Windows is about to delete for good."""
        if flags & 0x80:
            return 0
        seen["stopped"] = True
        return E_ABORT

    def after(this, flags, item, result, new):
        if result >= 0 and new:
            seen["binned"] = True
        return 0

    # The guard is an IFileOperationProgressSink. It lives as long as this function, so counting references is not needed.
    known = [bytes(guid(g)) for g in ("{00000000-0000-0000-C000-000000000046}", "{04B0F1A7-9490-44BC-96E1-4296A31252E2}")]

    def query(this, iid, out):
        fits = ctypes.string_at(iid, 16) in known
        ctypes.cast(out, ctypes.POINTER(P))[0] = this if fits else None
        return 0 if fits else ctypes.c_int32(0x80004002).value

    def ok(*args):
        return 0

    make = ctypes.WINFUNCTYPE
    methods = [make(H, P, P, P)(query), make(U, P)(lambda this: 1), make(U, P)(lambda this: 1), make(H, P)(ok), make(H, P, H)(ok),
               make(H, P, U, P, P)(ok), make(H, P, U, P, P, H, P)(ok), make(H, P, U, P, P, P)(ok), make(H, P, U, P, P, P, H, P)(ok),
               make(H, P, U, P, P, P)(ok), make(H, P, U, P, P, P, H, P)(ok), make(H, P, U, P)(before), make(H, P, U, P, H, P)(after),
               make(H, P, U, P, P)(ok), make(H, P, U, P, P, P, U, H, P)(ok), make(H, P, w.UINT, w.UINT)(ok)] + [make(H, P)(ok)] * 3
    table = (P * len(methods))(*[ctypes.cast(m, P).value for m in methods])
    guard = (P * 1)(ctypes.addressof(table))

    if ole.CoInitializeEx(None, 2) < 0:
        raise Blocked("bin-failed")
    work, item, name, cookie = P(), P(), P(), U()
    try:
        clsid, iid, shape = (guid(g) for g in ("{3AD05575-8857-4850-9277-11B85BDB8E09}", "{947AAB5F-0A5C-4C13-B4D6-4BF7836FC9F8}",
                                               "{43826D1E-E718-42EE-BC55-A1E261C37BFE}"))
        if ole.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(work)) < 0:
            raise Blocked("bin-failed")
        # no windows and no questions, undo, recycle on delete, stop at the first error
        if call(work, 5, U(0x4 | 0x10 | 0x40 | 0x200 | 0x400 | 0x80000 | 0x100000)) < 0:
            raise Blocked("bin-failed")
        if call(work, 3, ctypes.cast(guard, P), ctypes.pointer(cookie)) < 0:  # no guard, no deleting
            raise Blocked("bin-failed")
        if shell.SHCreateItemFromParsingName(S(path), None, ctypes.byref(shape), ctypes.byref(item)) < 0:
            raise Blocked("bin-failed")
        if call(item, 5, ctypes.c_uint(0x80058000), ctypes.pointer(name)) < 0:
            raise Blocked("bin-failed")
        same = os.path.normcase(ctypes.wstring_at(name.value)) == os.path.normcase(path)
        ole.CoTaskMemFree(name)
        if not same or call(work, 18, item, P()) < 0:
            raise Blocked("bin-failed")
        result = call(work, 21)
        call(work, 4, cookie)
        if seen["stopped"]:
            raise Blocked("bin-none")
        if not seen["binned"] and not os.path.lexists(path):
            raise Blocked("bin-lost")
        if result < 0 or not seen["binned"] or os.path.lexists(path):
            raise Blocked("bin-failed")
    finally:
        for obj in (item, work):
            if obj:
                call(obj, 2)
        ole.CoUninitialize()
