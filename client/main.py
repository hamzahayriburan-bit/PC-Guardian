from language import EN, tr
import json
import sys
import logging
import ctypes
if __name__=="__main__":
    ctypes.windll.ole32.CoInitializeEx(None, 2)
import desktop
import win32event
from contextlib import contextmanager
import tempfile
import tracker
from decisions import DecisionNotices
import tray
from game_end import GameEnd
import windows
from activity import MouseActivity
import panel
import remote
import time
import tkinter.messagebox as messagebox
from pathlib import Path

import customtkinter as ctk

from tracker import UsageTracker
from interface import GuardianInterface
from activity import is_user_active, running_game


BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"


def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


class PCGuardian:
    def __init__(self):
        self.config = load_config()

        ctk.set_appearance_mode("dark")
        self.root = ctk.CTk()
        self.root.after(300, lambda: self.root.iconbitmap(str(BASE_DIR / "guardian.ico")))
        self.ui = GuardianInterface(self.root, self.config)

        self.tracker = UsageTracker(
            self.config.get("daily_limit_minutes", 180)
        )

        self.games = UsageTracker(self.config.get("game_limit_minutes", 120),
                                  tracker.DATA_DIR / "games.json")
        self.notice = None
        self.end = GameEnd(self.games, self.config)
        self.decisions = DecisionNotices(self.root)
        self.budgets = tracker.Budgets(self.tracker, self.games, self.decisions.enqueue)
        self.game_warned = set()
        self.game_expired = False

        # 300 seconds = 5 minutes without keyboard/mouse input.
        self.idle_limit_seconds = int(
            self.config.get("idle_limit_seconds", 300)
        )

        self.mouse = MouseActivity()
        self.wait_unlock = False
        self.lock_failed = False
        self.ui.startup.configure(command=self.toggle_startup)
        if windows.startup_enabled():
            self.ui.startup.select()
        self.beacon = None
        self.server = None
        self.tray = None
        self.ui.exit.configure(command=self.exit_requested)
        self.ui.ask.configure(command=self.ask_time)
        self.bridge = remote.Bridge()
        self.ui.remote.configure(command=self.manage_connection)
        panel.connect_device(self)
        self.game = None
        self.game_start = 0
        self.warned = set()
        self.expired_notified = self.tracker.is_expired()
        self.root.protocol("WM_DELETE_WINDOW", self.minimize)
        self.update()

    def ask_time(self, game_only=False):
        if not self.server:
            messagebox.showinfo("PC Guardian", tr("Önce uzaktan yönetimi kurun.", 'Set up remote control first.'), parent=self.root)
            return
        if getattr(self, "request_form", None) and self.request_form.winfo_exists():
            self.request_form.lift()
            return
        win = self.request_form = ctk.CTkToplevel(self.root)
        win.title(tr("PC Guardian · Ek süre iste", 'PC Guardian · Request time'))
        win.geometry("440x400")
        win.configure(fg_color="#101827")
        win.attributes("-topmost", True)
        ctk.CTkLabel(win, text=tr("Ek süre iste", 'Request time'), font=("Segoe UI",22,"bold")).pack(pady=14)
        mode = ctk.CTkSegmentedButton(win, values=[tr("Normal kullanım", 'Everyday use'),tr("Oyun", 'Gaming')], height=34)
        mode.pack(fill="x", padx=26)
        mode.set(tr("Oyun", 'Gaming') if game_only or self.game else tr("Normal kullanım", 'Everyday use'))
        minutes = ctk.CTkEntry(win, placeholder_text=tr("Dakika","Minutes"), height=36)
        minutes.pack(fill="x", padx=26, pady=12)
        hint = ctk.CTkLabel(win, text=tr("Neden ek süre istiyorsun?  ·  İsteğe bağlı, 160 karakter", 'Why do you need more time?  ·  Optional, 160 characters'))
        hint.pack()
        note = ctk.CTkTextbox(win, height=84, wrap="word", font=("Segoe UI",14))
        note.pack(fill="x", padx=26, pady=5)
        drafts = {t:(str(t.requested or 15),t.reason) for t in (self.tracker,self.games)}
        target = None

        def select(value):
            nonlocal target
            if target:
                drafts[target] = minutes.get(), note.get("1.0","end-1c")
            target = self.games if value == tr("Oyun", 'Gaming') else self.tracker
            amount, reason = drafts[target]
            minutes.delete(0,"end")
            minutes.insert(0,amount)
            note.delete("1.0","end")
            note.insert("1.0",reason)
            cancel.configure(state="normal" if target.requested else "disabled")

        def submit(withdraw=False):
            try:
                amount = 0 if withdraw else int(minutes.get())
                if not withdraw and not 1 <= amount <= 1440:
                    raise ValueError()
            except ValueError:
                hint.configure(text=tr("1–1440 arasında tam dakika gir.", 'Enter a whole number from 1 to 1440.'), text_color="#FFC270")
                return
            try:
                target.ask(amount, note.get("1.0","end-1c"))
            except (ValueError, OSError) as exc:
                hint.configure(text=str(exc), text_color="#FFC270")
                return
            win.destroy()

        ctk.CTkButton(win,text=tr("Talebi gönder", 'Send request'),command=submit, height=36,
                      fg_color="#54E4C1", text_color="#101827").pack(fill="x",padx=26,pady=8)
        cancel = ctk.CTkButton(win,text=tr("Bekleyen talebi geri çek", 'Withdraw pending request'),fg_color="#344159",
                               command=lambda: submit(True))
        cancel.pack(fill="x",padx=26)
        mode.configure(command=select)
        select(mode.get())
        win.lift()

    def manage_connection(self):
        if not (tracker.DATA_DIR / "remote.json").exists() or tray.authorize(self.root):
            panel.connect_device(self, True)

    def minimize(self):
        if self.tray:
            self.tray.minimize()
        else:
            self.root.iconify()

    def exit_requested(self):
        if tray.authorize(self.root):
            self.close()
            return True
        return False

    def toggle_startup(self):
        try:
            if not tray.authorize(self.root):
                if windows.startup_enabled():
                    self.ui.startup.select()
                else:
                    self.ui.startup.deselect()
                return
            windows.set_startup(bool(self.ui.startup.get()))
        except OSError as exc:
            if windows.startup_enabled():
                self.ui.startup.select()
            else:
                self.ui.startup.deselect()
            messagebox.showerror(tr("Windows başlangıcı", 'Windows startup'), str(exc), parent=self.root)

    @staticmethod
    def format_time(seconds):
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02}:{minutes:02}:{seconds:02}"

    def update(self):
        game = running_game(self.config["games"])
        state = windows.locked()
        if state is not None:
            self.wait_unlock = state
        moved = self.mouse.recent(self.idle_limit_seconds)
        active = not self.wait_unlock and (is_user_active(self.idle_limit_seconds) or moved)
        day = self.tracker.today
        self.tracker.set_counting(active and not game)
        self.games.set_counting(active and bool(game))
        if day != self.tracker.today:
            self.game_warned.clear()
            self.game_expired = False
            self.warned.clear()
            self.expired_notified = False

        self.bridge.poll(self.budgets)
        requested = self.tracker.requested or self.games.requested
        self.request_label = tr("Talebi düzenle", 'Edit request') if requested else tr("Ek süre iste", 'Request time')
        left = self.games.get_remaining()
        end_status = self.end.tick(bool(game), self.wait_unlock)
        self.game_warned = {m for m in self.game_warned if left <= m * 60}
        if left:
            self.game_expired = False
        remaining = self.tracker.get_remaining()
        if remaining:
            self.expired_notified = False
            self.lock_failed = False
        elif not self.expired_notified:
            self.expired_notified = True
            if not self.wait_unlock:
                self.wait_unlock = windows.lock()
                self.lock_failed = not self.wait_unlock
                if self.lock_failed:
                    logging.error(tr("Windows kilit isteğini kabul etmedi.", 'Windows rejected the lock request.'))
        self.warned = {m for m in self.warned if remaining <= m * 60}
        ui = self.ui
        now = time.monotonic()
        if game != self.game:
            self.game = game
            self.game_start = now
        elapsed = self.format_time(int(now - self.game_start))

        if game and not left:
            status, color = end_status, ui.RED
        elif not remaining and not game:
            status = tr("Süre doldu · Kilit isteği başarısız", 'Time is up · Lock failed') if self.lock_failed else tr("Günlük kullanım süresi tamamlandı", 'Daily allowance used up')
            color = ui.RED
        elif self.wait_unlock:
            status, color = tr("Windows kilitli · Sayaç duraklatıldı", 'Windows locked · Timer paused'), ui.ORANGE
        elif not active:
            status, color = tr("Boşta · Sayaçlar duraklatıldı", 'Idle · Timers paused'), ui.ORANGE
        elif game:
            status, color = tr("Oyun modu  ·  Normal süre duraklatıldı", 'Gaming  ·  Everyday timer paused'), ui.ACCENT
        else:
            status, color = tr("Aktif · Süre sayılıyor", 'Active · Counting down'), ui.GREEN
        self.display_status, self.display_color = status, color
        if not getattr(ui, "covered", False):
            ui.ask.configure(text=self.request_label)
            ui.limit.configure(text=tr("Bugün  ·  ", 'Today  ·  ') + self.format_time(self.tracker.daily_limit))
            ui.timer_label.configure(text=self.format_time(remaining))
            ui.used_label.configure(text=self.format_time(self.tracker.get_used()))
            ui.refresh(1-remaining/max(1,self.tracker.daily_limit), color, game, elapsed,
                       left/max(1,self.games.daily_limit))
            ui.game_left.configure(text=self.format_time(left),text_color=ui.TEXT if left else ui.RED)
            ui.games.limit.configure(text=tr("Bugün  ·  ", 'Today  ·  ') + self.format_time(self.games.daily_limit))
            ui.status_label.configure(text=status, text_color=color)
        self.root.after(500, self.update)

        self.decisions.update(self.wait_unlock)
        if self.notice and self.notice.winfo_exists():
            if left or not game or self.wait_unlock:
                self.notice.destroy()
                self.notice = None
                self.game_expired = False
            else:
                self.countdown.configure(text=end_status)
        if self.wait_unlock:
            return
        if game and not left and not self.game_expired:
            self.game_expired = True
            self.notice = ctk.CTkToplevel(self.root)
            self.notice.title(tr("PC Guardian · Oyun süren doldu", 'PC Guardian · Game time is up'))
            self.notice.geometry("430x205")
            self.notice.attributes("-topmost", True)
            self.countdown = ctk.CTkLabel(self.notice, text=end_status,
                                          font=("Segoe UI", 19, "bold"), text_color=ui.ORANGE)
            self.countdown.pack(pady=(20, 8))
            ctk.CTkLabel(self.notice, text=tr("İlerlemeni kaydet. Süre sonunda desteklenen oyunlara\n"
                         "kapatma isteği gönderilir.", 'Save your progress. Supported games will be asked\nto close when the countdown ends.')).pack(pady=5)
            ctk.CTkButton(self.notice, text=tr("Ek oyun süresi iste", 'Request game time'), command=lambda: self.ask_time(True)).pack(pady=14)
            self.notice.after(2500, self.release_notice)
        current = left if game else remaining
        warned = self.game_warned if game else self.warned
        due = {m for m in self.config["warning_minutes"] if 0 < current <= m * 60}
        if due - warned:
            warned.update(due)
            label = tr("Oyun", 'Gaming') if game else tr("Normal kullanım", 'Everyday use')
            messagebox.showwarning("PC Guardian", (f'{label} · Time left {self.format_time(current)}' if EN else f"{label} · Kalan süre {self.format_time(current)}"),
                                   parent=self.root)

    def release_notice(self):
        if self.notice and self.notice.winfo_exists():
            self.notice.attributes("-topmost", False)

    def close(self):
        if self.tray:
            self.tray.stop()
        if self.beacon:
            self.beacon.close()
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        self.games.pause()
        self.tracker.pause()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


@contextmanager
def instance(name, notify=True):
    # Create the wake event first so a simultaneous launch cannot miss it.
    wake = win32event.CreateEvent(None, False, False, name + ".Show")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    mutex = kernel.CreateMutexW(None, False, name)
    error = ctypes.get_last_error()
    try:
        if not mutex:
            raise ctypes.WinError(error)
        if error == 183:
            if notify:
                win32event.SetEvent(wake)
            yield None
        else:
            yield wake
    finally:
        if mutex:
            kernel.CloseHandle(ctypes.c_void_p(mutex))
        wake.Close()


def watch_launch(root, wake):
    def poll():
        if win32event.WaitForSingleObject(wake, 0) == win32event.WAIT_OBJECT_0:
            root.deiconify()
            root.lift()
            (root.grab_current() or root).focus_force()
        root.after(250, poll)
    root.after(250, poll)


def start(wake):
    try:
        tracker.DATA_DIR.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=tracker.DATA_DIR / "errors.log", encoding="utf-8",
                            format="%(asctime)s %(message)s", level=logging.ERROR)
        app = PCGuardian()
        desktop.attach(app)
        watch_launch(app.root, wake)
        try:
            app.tray = tray.Tray(app, BASE_DIR / "guardian.ico")
        except Exception:
            logging.exception(tr("Sistem tepsisi kullanılamıyor", 'System tray unavailable'))

        def report(*error):
            logging.error(tr("Arayüz hatası", 'Interface error'), exc_info=error)
            messagebox.showerror("PC Guardian", tr("Takip kesintiye uğradı. Uygulamayı yeniden açın.", 'Tracking interrupted. Reopen the application.'),
                                 parent=app.root)
            app.root.destroy()

        app.root.report_callback_exception = report
        app.run()
    except Exception as exc:
        logging.exception(tr("Başlatma hatası", 'Startup error'))
        messagebox.showerror("PC Guardian", str(exc))



def check_desktop(app, admin=False):
    desktop.attach(app, admin)
    def wait_for_paint():
        if app.desktop.visible:
            app.root.quit()
        else:
            app.root.after(80, wait_for_paint)
    app.root.after(80, wait_for_paint)
    timeout = app.root.after(12000, app.root.quit)
    app.root.mainloop()
    app.root.after_cancel(timeout)
    if not app.desktop.visible:
        raise RuntimeError("WebView2 interface did not load")


def self_test():
    with tempfile.TemporaryDirectory() as folder:
        tracker.DATA_DIR = Path(folder)
        tracker.DATA_FILE = Path(folder) / "usage.json"
        app = PCGuardian()
        app.root.withdraw()
        check_desktop(app)
        import pystray
        from PIL import Image
        Image.open(BASE_DIR / "guardian.ico").load()
        errors = []
        app.root.report_callback_exception = lambda *args: errors.append(args)
        app.root.after(1500, app.root.quit)
        app.run()
        app.tracker.save()
        remote.setup(tracker.DATA_DIR, "temporary-test-credential")
        with remote.Server(tracker.DATA_DIR, UsageTracker().command, ("127.0.0.1", 0)) as server:
            try:
                result = remote.request("127.0.0.1", server.auth["code"], "temporary-test-credential",
                                        "status", port=server.server_address[1])
                assert result["base"] == app.tracker.base
            finally:
                server.shutdown()
        loaded = UsageTracker()
        assert loaded.used_seconds == app.tracker.used_seconds
        assert app.ui.timer_label.cget("text") != "--:--:--"
        app.close()
        if errors:
            raise errors[0][1]


if __name__ == "__main__":
    import updates
    if sys.argv[1:] == ["--check-feed"]:
        try:
            updates.verify(updates.fetch("latest.json"))
        except Exception:
            sys.exit(2)
        sys.exit(0)
    updates.redirect()
    is_admin = Path(sys.executable).stem.casefold() == "yonetici" or "--admin" in sys.argv
    if "--self-test" in sys.argv:
        if is_admin:
            admin = panel.Admin()
            admin.root.withdraw()
            check_desktop(admin, True)
            admin.dashboard()
            admin.root.after(500, admin.root.destroy)
            admin.root.mainloop()
        else:
            self_test()
    else:
        name = r"Local\PCGuardian.Admin" if is_admin else r"Local\PCGuardian.Desktop"
        with instance(name, notify="--auto-panel" not in sys.argv) as wake:
            if wake is not None:
                if is_admin:
                    admin = panel.Admin()
                    admin.start_desktop(BASE_DIR / "guardian.ico", "--auto-panel" in sys.argv)
                    desktop.attach(admin, True)
                    watch_launch(admin.root, wake)
                    admin.root.mainloop()
                else:
                    start(wake)
