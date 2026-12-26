import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import sys
import winreg
import updates

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "PCGuardian"


def startup_command(install=False):
    if getattr(sys, "frozen", False):
        return f'"{updates.startup("PC Guardian.exe", install)}"'
    return f'"{sys.executable}" "{Path(__file__).with_name("main.py").resolve()}"'


def startup_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            return updates.registered(winreg.QueryValueEx(key, NAME)[0], startup_command())
    except OSError:
        return False


def set_startup(enabled):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            command = startup_command(True)
            if len(command) > 260:
                raise OSError("Klasör yolu çok uzun. Daha kısa bir klasör seçin.")
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, NAME)
            except FileNotFoundError:
                pass


class SessionInfo(c.Structure):
    # WTSINFOEXW level 1 starts on an eight-byte boundary.
    _fields_ = [("level", w.DWORD), ("padding", w.DWORD), ("session", w.DWORD),
                ("state", w.DWORD), ("flags", w.LONG)]


def locked():
    api = c.windll.wtsapi32
    ptr = c.c_void_p()
    size = w.DWORD()
    if not api.WTSQuerySessionInformationW(None, -1, 25, c.byref(ptr), c.byref(size)):
        return None
    try:
        if size.value >= c.sizeof(SessionInfo):
            info = SessionInfo.from_address(ptr.value)
            if info.level == 1 and info.flags in (0, 1):
                return info.flags == 0 or info.state != 0
        return None
    finally:
        api.WTSFreeMemory(ptr)


def lock():
    return bool(c.windll.user32.LockWorkStation())
