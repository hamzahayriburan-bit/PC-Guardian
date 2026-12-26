"""Per-user signed, side-by-side Windows updates."""
from language import EN, tr
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from zipfile import ZipFile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

VERSION = json.loads(Path(__file__).with_name("config.json").read_text("utf8"))["version"]
ROOT = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "PCGuardian"
BASE = "https://raw.githubusercontent.com/hamzahayriburan-bit/PC-Guardian/updates/"
PUBLIC = bytes.fromhex("9aa360cc8fd8c58c93d9975fff2d7398622fd27121ad302a8d65fd598e34b943")
FILES = ("PC Guardian.exe", "Yonetici.exe")
FROZEN = getattr(sys, "frozen", False)
CURRENT = ROOT / "current.json"
AUTO = ROOT / "automatic"


def version(v):
    if not re.fullmatch(r"(0|[1-9]\d{0,5})(\.(0|[1-9]\d{0,5})){2}", v, re.ASCII):
        raise ValueError("version")
    return tuple(map(int, v.split(".")))


def verify(raw):
    data = json.loads(raw)
    v, digest = data["version"], data["sha256"]
    version(v)
    Ed25519PublicKey.from_public_bytes(PUBLIC).verify(
        bytes.fromhex(data["signature"]), f"PCGuardian/{v}/{digest}".encode())
    return v, digest


def installed(folder):
    return all((folder / f).is_file() for f in (*FILES, "_internal/config.json"))


def startup(exe, install=False):
    if not FROZEN:
        return sys.executable
    folder = ROOT / VERSION
    if install and not installed(folder):
        ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            src = Path(sys.executable).parent
            target = Path(tmp) / "app"
            shutil.copytree(src / "_internal", target / "_internal")
            for name in FILES:
                shutil.copy2(src / name, target / name)
            target.rename(folder)
    return folder / exe


def registered(value, command):
    if value == command:
        return True
    if FROZEN:
        old = Path(value.split('"')[1]) if '"' in value else None
        if old and old.parent.parent == ROOT and old.is_file():
            return value == command.replace(str(ROOT / VERSION), str(old.parent), 1)
    return False


def redirect():
    if not FROZEN or "--self-test" in sys.argv:
        return
    try:
        v, _ = verify(CURRENT.read_bytes())
        if version(v) > version(VERSION) and installed(ROOT / v):
            role = int(Path(sys.executable).name == FILES[1] or "--admin" in sys.argv)
            subprocess.Popen([ROOT / v / FILES[role], *sys.argv[1:]],
                             env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
            sys.exit()
    except Exception:
        pass  # Offline, missing or invalid pointer: use the running build.


def fetch(name):
    import pythoncom
    from win32com.client.dynamic import Dispatch
    pythoncom.CoInitialize()
    try:
        req = Dispatch("WinHttp.WinHttpRequest.5.1")
        req.SetTimeouts(5000, 8000, 8000, 45000)
        req.Open("GET", BASE + name, False)
        req.SetRequestHeader("Cache-Control", "no-cache")
        req.Send()
        if req.Status != 200:
            raise OSError(req.Status)
        return bytes(req.ResponseBody)
    finally:
        pythoncom.CoUninitialize()


def check():
    raw = fetch("latest.json")
    v, digest = verify(raw)
    if version(v) <= version(VERSION):
        return tr("Güncel", 'Up to date')
    ROOT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        temp = Path(temp)
        dest = ROOT / v
        if not installed(dest):
            data = fetch(f"PCGuardian-{v}.zip")
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("checksum")
            archive = temp / "package.zip"
            archive.write_bytes(data)
            with ZipFile(archive) as z:
                for item in z.namelist():
                    if not item.startswith("PC Guardian/") or ".." in item.split("/") or "\\" in item or ":" in item:
                        raise ValueError("archive")
                z.extractall(temp)
            app = temp / "PC Guardian"
            if not installed(app) or json.loads((app / "_internal/config.json").read_text("utf8"))["version"] != v:
                raise ValueError("package")
            for exe in FILES:
                subprocess.run([app / exe, "--self-test"], check=True, timeout=45,
                               env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
            app.rename(dest)
        pointer = temp / "latest.json"
        pointer.write_bytes(raw)
        pointer.replace(CURRENT)
    return (f'v{v} ready' if EN else f"v{v} hazır")


def button(header):
    import customtkinter as ctk
    from tkinter import messagebox
    result = queue.SimpleQueue()
    busy = False

    def worker():
        try:
            result.put(check())
        except Exception:
            result.put(tr("Kontrol başarısız", 'Check failed'))

    def poll():
        nonlocal busy
        if result.empty():
            btn.after(350, poll)
            return
        busy = False
        status = result.get()
        btn.configure(text=status, text_color="#FFAD91" if tr("başarısız", 'failed') in status else "#61EBD0")

    def run():
        nonlocal busy
        if not busy:
            busy = True
            btn.configure(text="Denetleniyor…")
            threading.Thread(target=worker, daemon=True).start()
            poll()

    def periodic():
        if AUTO.exists():
            run()
        btn.after(21600000, periodic)

    def choose():
        if not FROZEN:
            messagebox.showinfo("PC Guardian", tr("Güncellemeler Windows paketinde kullanılabilir.", 'Updates are available in the Windows package.'), parent=header)
            return
        try:
            if AUTO.exists():
                if messagebox.askyesno(tr("Otomatik güncelleme açık", 'Automatic updates on'),
                        tr("Otomatik indirme kapatılsın mı?\nHayır ile şimdi denetleyebilirsin.", 'Disable automatic downloads?\nChoose No to check now.'), parent=header):
                    AUTO.unlink(missing_ok=True)
                    btn.configure(text=tr("Güncelleme kapalı", 'Updates off'))
                else:
                    run()
            elif messagebox.askyesno("PC Guardian • " + VERSION,
                    tr("GitHub’dan imzalı güncellemeler otomatik indirilsin mi?\n\n"
                    "Açılışta ve 6 saatte bir denetlenir. Yeni sürüm uygulamayı tamamen kapatıp "
                    "açtığında etkinleşir. Bu ayar bu Windows hesabı için geçerlidir.", 'Automatically download signed updates from GitHub?\n\nChecks run on launch and every six hours. Fully exit and reopen the app to use a new version. This setting applies to this Windows account.'), parent=header):
                ROOT.mkdir(parents=True, exist_ok=True)
                AUTO.touch()
                run()
        except OSError as exc:
            messagebox.showerror(tr("Güncelleme", 'Update'), str(exc), parent=header)

    btn = ctk.CTkButton(header, text=tr("Güncellemeler", 'Updates'), width=116, height=31, corner_radius=15,
                        fg_color="#1C2C46", hover_color="#324969", command=choose)
    btn.pack(side="right", padx=10)
    if FROZEN and "--self-test" not in sys.argv:
        btn.after(3000, periodic)
    return btn
