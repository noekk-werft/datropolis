"""Shows (read only) which taskbar identity the visible windows of a process carry. python show_identity.py PID"""
import ctypes
import sys
from ctypes import wintypes as w


class GUID(ctypes.Structure):
    _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]


class KEYNAME(ctypes.Structure):
    _fields_ = [("fmt", GUID), ("pid", w.DWORD)]


class VALUE(ctypes.Structure):
    _fields_ = [("vt", w.USHORT), ("r", w.USHORT * 3), ("text", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]


ole, shell, user = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32"), ctypes.WinDLL("user32")
ole.CoInitializeEx(None, 2)
fmt, iid = GUID(), GUID()
ole.CLSIDFromString("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}", ctypes.byref(fmt))
ole.CLSIDFromString("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}", ctypes.byref(iid))


@ctypes.WINFUNCTYPE(w.BOOL, ctypes.c_void_p, ctypes.c_void_p)
def each(hwnd, _):
    owner = w.DWORD()
    user.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(owner))
    if owner.value == int(sys.argv[1]) and user.IsWindowVisible(ctypes.c_void_p(hwnd)):
        title = ctypes.create_unicode_buffer(200)
        user.GetWindowTextW(ctypes.c_void_p(hwnd), title, 200)
        store = ctypes.c_void_p()
        shell.SHGetPropertyStoreForWindow(ctypes.c_void_p(hwnd), ctypes.byref(iid), ctypes.byref(store))
        table = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        get = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(table[5])
        print(hwnd, repr(title.value))
        for n in (2, 3, 4, 5):
            v = VALUE()
            get(store, ctypes.byref(KEYNAME(fmt, n)), ctypes.byref(v))
            print("  ", n, v.vt, v.text if v.vt == 31 else None)
    return True


user.EnumWindows(each, None)
