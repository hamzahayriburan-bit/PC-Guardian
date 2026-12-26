import ctypes
from ctypes import Structure, wintypes


class LASTINPUTINFO(Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("dwTime", wintypes.DWORD),
    ]


def get_idle_seconds():
    """Return seconds since the last keyboard or mouse input."""
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)

    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return float("inf")

    current_tick = ctypes.windll.kernel32.GetTickCount()
    elapsed_ms = (current_tick - info.dwTime) & 0xFFFFFFFF
    if elapsed_ms > 0xFFFFFFFF - 10000:
        return 0
    return elapsed_ms / 1000.0


def is_user_active(idle_limit_seconds=300):
    return get_idle_seconds() < idle_limit_seconds


def window_pids():
    """Include minimized game windows, skip invisible background helpers."""
    user = ctypes.windll.user32
    pids = set()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(hwnd, _):
        if user.IsWindowVisible(wintypes.HWND(hwnd)) and user.GetWindowTextLengthW(wintypes.HWND(hwnd)):
            pid = wintypes.DWORD()
            user.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
            pids.add(pid.value)
        return True

    user.EnumWindows(collect, 0)
    return pids


def library_game(path):
    from pathlib import PureWindowsPath
    parts = PureWindowsPath(path).parts
    if len(parts) < 3:
        return None
    exe = parts[-1].casefold()
    if any(word in exe for word in ("launcher", "helper", "crash", "setup", "updater",
                                     "installer", "reporter", "overlay", "anticheat")):
        return None
    folders = [part.casefold() for part in parts]
    for i in range(len(parts) - 2):
        if folders[i:i+2] == ["steamapps", "common"] and i+3 < len(parts):
            title = parts[i+2]
            if title.casefold() not in {"steamworks shared", "steamvr", "wallpaper_engine"}:
                return title
        if folders[i] == "xboxgames" and folders[i+2] == "content" and i+3 < len(parts):
            return parts[i+1]
    return None


class ProcessEntry(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
        ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
        ("parent", wintypes.DWORD), ("priority", wintypes.LONG), ("flags", wintypes.DWORD),
        ("name", wintypes.WCHAR * 260),
    ]


def process_names():
    """Read names in one Windows snapshot without opening every process."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    raw = kernel.CreateToolhelp32Snapshot(2, 0)
    if raw == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    handle = wintypes.HANDLE(raw)
    try:
        item = ProcessEntry()
        item.size = ctypes.sizeof(item)
        found = kernel.Process32FirstW(handle, ctypes.byref(item))
        entries = {}
        while found:
            entries[item.pid] = item.name
            found = kernel.Process32NextW(handle, ctypes.byref(item))
        if ctypes.get_last_error() != 18:  # ERROR_NO_MORE_FILES
            raise ctypes.WinError(ctypes.get_last_error())
        return entries
    finally:
        kernel.CloseHandle(handle)


def running_game(games):
    import psutil
    try:
        entries = process_names()
    except OSError:
        return fallback_game(games)
    names = {exe.casefold(): title for exe, title in games.items()}
    for name in entries.values():
        if name.casefold() in names:
            return names[name.casefold()]
    for pid in sorted(window_pids().intersection(entries)):
        try:
            title = library_game(psutil.Process(pid).exe())
        except (psutil.Error, OSError, ValueError):
            continue
        if title:
            return title
    return None


def fallback_game(games):
    import psutil

    names = {exe.casefold(): title for exe, title in games.items()}
    processes = {}
    for process in psutil.process_iter(["name"]):
        name = (process.info["name"] or "").casefold()
        if name in names:
            return names[name]
        processes[process.pid] = process

    for pid in sorted(window_pids().intersection(processes)):
        try:
            title = library_game(processes[pid].exe())
        except (psutil.Error, OSError, ValueError):
            continue
        if title:
            return title
    return None



class MouseActivity:
    """Keep a second idle clock when Windows reports stale last-input ticks."""
    def __init__(self):
        self.position = None
        self.moved = float("-inf")

    def recent(self, seconds):
        import time
        point = wintypes.POINT()
        now = time.monotonic()
        if ctypes.windll.user32.GetCursorPos(ctypes.byref(point)):
            position = point.x, point.y
            if self.position is not None and self.position != position:
                self.moved = now
            self.position = position
        return now - self.moved < seconds
