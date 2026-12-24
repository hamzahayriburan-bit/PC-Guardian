import json
import logging
import queue
import threading
from tkinter import messagebox, simpledialog
import hmac

import remote
import tracker


def authorize(root):
    path = tracker.DATA_DIR / "remote.json"
    try:
        auth = json.loads(path.read_text())
    except FileNotFoundError:
        return messagebox.askyesno("PC Guardian", "Yönetici şifresi kurulmadı. Devam edilsin mi?", parent=root)
    except (ValueError, OSError):
        messagebox.showerror("PC Guardian", "Yönetici ayarları okunamadı.", parent=root)
        return False
    password = simpledialog.askstring("PC Guardian", "Yönetici şifresi", show="*", parent=root)
    if password is None:
        return False
    try:
        if hmac.compare_digest(remote.derive(password, auth["salt"]), auth["verifier"]):
            return True
    except (TypeError, KeyError, ValueError):
        pass
    messagebox.showerror("PC Guardian", "Şifre doğrulanamadı.", parent=root)
    return False


class Tray:
    def __init__(self, app, image, admin=False):
        import pystray
        from PIL import Image
        self.app = app
        self.actions = queue.Queue()
        self.ready = threading.Event()
        label = "Yönetici paneli" if admin else "Kullanım takibi"
        self.icon = pystray.Icon("PCGuardianAdmin" if admin else "PCGuardian",
            Image.open(image), "PC Guardian · " + label,
            pystray.Menu(pystray.MenuItem("Yönetici panelini aç" if admin else "PC Guardian’ı aç", lambda: self.actions.put("open"), default=True),
                         pystray.MenuItem("Paneli tamamen kapat" if admin else "Çıkış", lambda: self.actions.put("exit"))))
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        app.root.after(200, self.poll)

    def run(self):
        def setup(icon):
            icon.visible = True
            self.ready.set()
        try:
            self.icon.run(setup)
        except Exception:
            logging.exception("Sistem tepsisi başlatılamadı")
        finally:
            self.ready.clear()

    def show(self):
        self.app.root.deiconify()
        self.app.root.lift()

    def minimize(self):
        if self.ready.is_set():
            self.app.root.withdraw()
        else:
            self.app.root.iconify()

    def poll(self):
        if not self.thread.is_alive() and self.app.root.state() == "withdrawn":
            self.show()
        if not self.actions.empty():
            action = self.actions.get_nowait()
            self.show()
            if action == "exit" and self.app.exit_requested():
                return
        self.app.root.after(200, self.poll)

    def stop(self):
        self.icon.stop()
