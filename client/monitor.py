from language import EN, tr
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
            logging.exception(tr("Bağlantı kaydı yazılamadı", 'Could not save connection history'))

    def received(self, host, data):
        self.host = host
        if self.offline:
            self.record(tr("Bağlantı geri geldi · ", 'Reconnected · ') + clock(time.monotonic()-self.since))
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
        self.record((f'Disconnected · Last response {self.last_stamp} · {self.left}' if EN else f"Bağlantı kesildi · Son yanıt {self.last_stamp} · {self.left}"))
        self.alert()

    def alert(self):
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except RuntimeError:
            pass
        popup = self.popup = ctk.CTkToplevel(self.root)
        popup.title(tr("PC Guardian · Bağlantı kesildi", 'PC Guardian · Disconnected'))
        popup.geometry("440x235")
        popup.configure(fg_color="#080F1D")
        popup.attributes("-topmost", True)
        ctk.CTkLabel(popup, text=tr("Bağlantı kesildi", 'Disconnected'), text_color="#FF8493",
                     font=("Segoe UI",22,"bold")).pack(pady=(18,6))
        ctk.CTkLabel(popup, text=(f'{self.host}   ·   Last response {self.last_stamp}\nEveryday / gaming left     {self.left}\nCause unknown.' if EN else f"{self.host}   ·   Son yanıt {self.last_stamp}\n"
                     f"Kalan normal / oyun     {self.left}\nNeden belirlenemedi.")).pack(pady=6)
        duration = ctk.CTkLabel(popup, text="", text_color="#FFC270")
        duration.pack()
        ctk.CTkButton(popup, text=tr("Tamam", 'OK'), fg_color="#5EE7C3",text_color="#080F1D",corner_radius=14,command=popup.destroy).pack(pady=10)
        def tick():
            duration.configure(text=tr("Kesinti   ","Offline   ") + clock(time.monotonic()-self.since))
            popup.after(1000, tick)
        tick()
        popup.lift()

    def show(self):
        if self.window and self.window.winfo_exists():
            self.window.lift()
            return
        win = self.window = ctk.CTkToplevel(self.root)
        win.title(tr("PC Guardian · Kullanım geçmişi", 'PC Guardian · Usage history'))
        win.geometry("680x540")
        win.configure(fg_color="#0C101B")
        title = ctk.CTkLabel(win, text="", font=("Segoe UI",18,"bold"))
        title.pack(pady=(18,10))
        tabs = ctk.CTkTabview(win, fg_color="#080F1D")
        tabs.pack(fill="both", expand=True, padx=18, pady=(0,18))
        def box(name):
            b = ctk.CTkTextbox(tabs.add(name), font=("Consolas",14), wrap="word", spacing3=6)
            b.pack(fill="both",expand=True)
            return b
        usage = box(tr("Günlük süreler", 'Daily totals'))
        events = box(tr("Bağlantı geçmişi", 'Connection history'))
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
            title.configure(text=self.host + (tr("   ·   Çevrimdışı", '   ·   Offline') if self.offline else tr("   ·   Bağlı", '   ·   Connected')))
            rows = [tr("Tarih           Normal        Oyun          Toplam","Date            Everyday      Gaming        Total"), ""]
            for day, normal, game in self.days:
                rows.append(f"{day}      {clock(normal)}      {clock(game)}      {clock(normal+game)}")
            fill(usage, "\n".join(rows) if self.days else tr("Kayıt yok. İstemci sürümünü kontrol edin.", 'No records. Check client version.'))
            fill(events, "\n".join(self.events) or tr("Kaydedilmiş kesinti yok.", 'No outages recorded.'))
            win.after(1500,refresh)
        refresh()

    def close(self):
        for win in (self.popup,self.window):
            if win and win.winfo_exists():
                win.destroy()
