import json
import logging
import time
import winsound
from datetime import datetime
import customtkinter as ctk
import tracker


def clock(seconds):
    h, rest = divmod(int(seconds), 3600)
    return f"{h:02}:{rest//60:02}:{rest%60:02}"


def stamp():
    return datetime.now().strftime("%d.%m.%Y %H:%M:%S")


class Monitor:
    def __init__(self, root, code, host):
        self.root = root
        self.host = host
        self.path = tracker.DATA_DIR / ("events-" + code + ".json")
        self.offline = False
        self.popup = self.window = None
        self.last = None
        self.days = []
        try:
            self.events = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(self.events, list):
                self.events = []
        except (OSError, ValueError):
            self.events = []

    def record(self, text):
        self.events = [stamp() + "   " + text] + self.events[:99]
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.events), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            logging.exception("Bağlantı kaydı yazılamadı")

    def received(self, host, data):
        self.host = host
        if self.offline:
            self.record("Bağlantı geri geldi · " + clock(time.monotonic()-self.since))
            if self.popup and self.popup.winfo_exists():
                self.popup.destroy()
        self.offline = False
        self.last = time.monotonic()
        self.last_stamp = stamp()
        self.days = data.get("history", [])
        self.left = clock(data["remaining"]) + "   /   " + clock(data.get("game", {}).get("remaining",0))

    def lost(self):
        if self.offline or self.last is None:
            return
        self.offline = True
        self.since = time.monotonic()
        self.record(f"Bağlantı kesildi · Son yanıt {self.last_stamp} · {self.left}")
        self.alert()

    def alert(self):
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except RuntimeError:
            pass
        popup = self.popup = ctk.CTkToplevel(self.root)
        popup.title("PC Guardian · Bağlantı kesildi")
        popup.geometry("440x235")
        popup.configure(fg_color="#151C2B")
        popup.attributes("-topmost", True)
        ctk.CTkLabel(popup, text="Bağlantı kesildi", text_color="#FF8493",
                     font=("Segoe UI",22,"bold")).pack(pady=(18,6))
        ctk.CTkLabel(popup, text=f"{self.host}   ·   Son yanıt {self.last_stamp}\n"
                     f"Kalan normal / oyun     {self.left}\nNeden belirlenemedi.").pack(pady=6)
        duration = ctk.CTkLabel(popup, text="", text_color="#FFC270")
        duration.pack()
        ctk.CTkButton(popup, text="Tamam", command=popup.destroy).pack(pady=10)
        def tick():
            duration.configure(text="Kesinti   " + clock(time.monotonic()-self.since))
            popup.after(1000, tick)
        tick()
        popup.lift()

    def show(self):
        if self.window and self.window.winfo_exists():
            self.window.lift()
            return
        win = self.window = ctk.CTkToplevel(self.root)
        win.title("PC Guardian · Kullanım geçmişi")
        win.geometry("680x540")
        win.configure(fg_color="#0C101B")
        title = ctk.CTkLabel(win, text="", font=("Segoe UI",18,"bold"))
        title.pack(pady=(18,10))
        tabs = ctk.CTkTabview(win, fg_color="#151C2B")
        tabs.pack(fill="both", expand=True, padx=18, pady=(0,18))
        def box(name):
            b = ctk.CTkTextbox(tabs.add(name), font=("Consolas",14), wrap="word", spacing3=6)
            b.pack(fill="both",expand=True)
            return b
        usage = box("Günlük süreler")
        events = box("Bağlantı geçmişi")
        def fill(widget, text):
            if widget.get("1.0", "end-1c") == text:
                return
            pos = widget.yview()[0]
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            widget.insert("1.0",text)
            widget.configure(state="disabled")
            widget.yview_moveto(pos)
        def refresh():
            title.configure(text=self.host + ("   ·   Çevrimdışı" if self.offline else "   ·   Bağlı"))
            rows = ["Tarih           Normal        Oyun          Toplam", ""]
            for day, normal, game in self.days:
                rows.append(f"{day}      {clock(normal)}      {clock(game)}      {clock(normal+game)}")
            fill(usage, "\n".join(rows) if self.days else "Kayıt yok. İstemci sürümünü kontrol edin.")
            fill(events, "\n".join(self.events) or "Kaydedilmiş kesinti yok.")
            win.after(1500,refresh)
        refresh()

    def close(self):
        for win in (self.popup,self.window):
            if win and win.winfo_exists():
                win.destroy()
