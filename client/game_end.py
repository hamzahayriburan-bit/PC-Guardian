"""Request a normal close only for known game windows in this desktop."""
from language import EN, tr
import ctypes
from ctypes import wintypes as w
import time
import psutil

SUPPORTED = frozenset("""
RobloxPlayerBeta.exe RobloxPlayer.exe RobloxPlayerBeta-Win64-Shipping.exe
cs2.exe re3.exe VALORANT-Win64-Shipping.exe FortniteClient-Win64-Shipping.exe
Minecraft.Windows.exe GTA5.exe GTA5_Enhanced.exe RocketLeague.exe Overwatch.exe
""".casefold().split()) | {"league of legends.exe"}


def game_windows(names):
    user = ctypes.windll.user32
    result = {}

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def collect(handle, _):
        hwnd = w.HWND(handle)
        if not user.IsWindowVisible(hwnd) or not user.GetWindowTextLengthW(hwnd):
            return True
        if user.GetWindow(hwnd, 4):  # GW_OWNER: skip owned dialogs
            return True
        pid = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        try:
            process = psutil.Process(pid.value)
            if process.name().casefold() in names:
                result.setdefault((pid.value, process.create_time()), handle)
        except (psutil.Error, OSError, ValueError):
            pass
        return True

    user.EnumWindows(collect, 0)
    return result


def request_close(identity, handle):
    user = ctypes.windll.user32
    pid = w.DWORD()
    hwnd = w.HWND(handle)
    user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value != identity[0]:
        return False
    try:
        process = psutil.Process(pid.value)
        if process.create_time() != identity[1] or process.name().casefold() not in SUPPORTED:
            return False
    except (psutil.Error, OSError, ValueError):
        return False
    return bool(user.PostMessageW(hwnd, 0x0010, 0, 0))  # WM_CLOSE


class GameEnd:
    def __init__(self, games, config):
        self.games = games
        self.names = SUPPORTED.intersection(name.casefold() for name in config["games"])
        self.sent = {}
        self.last_check = float("-inf")

    def tick(self, playing, locked):
        if self.games.get_remaining():
            self.sent.clear()
            return ""
        if not self.games.deadline:
            self.games.deadline = time.time() + (300 if playing else 0)
            self.games.save()
        if not playing:
            return ""
        seconds = self.games.grace()
        if seconds:
            return (f'Save your progress in {seconds // 60:02}:{seconds % 60:02}' if EN else f"Kaydetmek için {seconds//60:02}:{seconds%60:02} kaldı")
        if locked:
            return tr("Oyun süresi doldu", 'Game time is up')
        now = time.monotonic()
        if now - self.last_check >= 1:
            self.last_check = now
            for identity, handle in game_windows(self.names).items():
                if identity not in self.sent:
                    self.sent[identity] = request_close(identity, handle)
        if any(self.sent.values()):
            return tr("Kapatma istendi · Oyunu kontrol et", 'Close requested · Check your game')
        return tr("Süre doldu · Oyunu kapat", 'Time is up · Close your game')
