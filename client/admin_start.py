"""Per-user login settings for the management panel only."""
import sys
import updates
from pathlib import Path
import winreg
import win32cred
import pywintypes

from windows import RUN
import discovery

NAME = "PCGuardianAdmin"
TARGET = "PCGuardian/Panel/AutomaticLogin"
ERRORS = (OSError, ValueError, TypeError, KeyError, pywintypes.error)


def command(install=False):
    cmd = f'"{updates.startup("Yonetici.exe", install)}"'
    if not getattr(sys, "frozen", False):
        cmd += f' "{Path(__file__).with_name("main.py").resolve()}"'
    return cmd + " --admin --auto-panel"


def enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            return updates.registered(winreg.QueryValueEx(key, NAME)[0], command())
    except OSError:
        return False


def delete_secret():
    try:
        win32cred.CredDelete(TARGET, win32cred.CRED_TYPE_GENERIC, 0)
    except pywintypes.error as exc:
        if exc.winerror != 1168:
            raise


def enable(code, password):
    cmd = command(True)
    if len(cmd) > 260:
        raise ValueError("Panel klasörünün yolu çok uzun.")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as key:
        win32cred.CredWrite(dict(Type=win32cred.CRED_TYPE_GENERIC, TargetName=TARGET,
                                UserName=code, CredentialBlob=password,
                                Persist=win32cred.CRED_PERSIST_LOCAL_MACHINE), 0)
        try:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, cmd)
        except OSError:
            delete_secret()
            raise


def disable():
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as key:
        try:
            winreg.DeleteValue(key, NAME)
        except FileNotFoundError:
            pass
    delete_secret()


def restore(saved):
    if not enabled():
        return None
    credential = win32cred.CredRead(TARGET, win32cred.CRED_TYPE_GENERIC, 0)
    code = credential["UserName"]
    if code not in saved or not discovery.valid(saved[code], code):
        return None
    blob = credential["CredentialBlob"]
    return saved[code], code, blob if isinstance(blob, str) else blob.decode("utf-16-le")
