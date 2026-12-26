"""Actionable extra-time requests, independent of the dashboard's selected tab."""
from language import EN, tr
import winsound
import customtkinter as ctk


class Requests:
    def __init__(self, admin):
        self.admin = admin
        self.window = None
        self.active = {}
        self.dismissed = set()
        self.buttons = {}
        self.fields = {}
        self.drafts = {}
        self.sending = None

    def close(self):
        if self.window and self.window.winfo_exists():
            for ident, field in self.fields.items():
                if ident in self.active:
                    self.drafts[ident] = field.get()
            self.window.destroy()
        self.window = None
        self.buttons.clear()
        self.fields.clear()
        self.drafts = {k:v for k,v in self.drafts.items() if k in self.active}

    def later(self):
        self.dismissed.update(self.active)
        self.close()

    def sync(self, data):
        current = {}
        for gaming, item in ((False, data), (True, data.get("game", {}))):
            if item.get("request_id") and item.get("requested"):
                current[item["request_id"]] = (gaming, item["requested"], item.get("reason",""))
        fresh = current.keys() - self.active.keys()
        self.dismissed.intersection_update(current)
        if self.sending not in current:
            self.sending = None
        changed = self.active != current
        self.active = current
        if changed:
            self.draw()
        if fresh:
            try:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except RuntimeError:
                pass

    def reopen(self, ident):
        if ident in self.active:
            self.dismissed.discard(ident)
            self.draw()
            self.fields[ident].focus_set()

    def decide(self, ident, action):
        if self.sending or ident not in self.active:
            return
        if self.admin.pending or self.admin.busy not in (False, "status"):
            if self.window:
                self.hint.configure(text=tr("İşlem sürüyor. Birazdan tekrar deneyin.", 'Working. Try again shortly.'))
            return
        gaming, minutes, reason = self.active[ident]
        reply = self.fields[ident].get() if ident in self.fields else self.drafts.get(ident,"")
        if len(reply) > 160:
            self.reopen(ident)
            self.hint.configure(text=tr("Mesaj en fazla 160 karakter olabilir.", 'Messages may contain up to 160 characters.'))
            return
        self.sending = ident
        for button in self.buttons.values():
            button.configure(state="disabled")
        if self.window:
            self.hint.configure(text=tr("Yanıt gönderiliyor…", 'Sending reply…'))
        self.admin.call(action, minutes, gaming, ident, reply.strip())

    def draw(self):
        self.close()
        items = [(i, pair) for i, pair in self.active.items() if i not in self.dismissed]
        if not items:
            return
        win = self.window = ctk.CTkToplevel(self.admin.root)
        win.title(tr("PC Guardian · Ek süre talebi", 'PC Guardian · Time request'))
        win.configure(fg_color="#080F1D")
        win.protocol("WM_DELETE_WINDOW", self.later)
        win.attributes("-topmost", True)
        width, height = 460, 104 + 250 * len(items)
        x = max(0, win.winfo_screenwidth()-width-35)
        y = max(0, win.winfo_screenheight()-height-105)
        win.geometry(f"{width}x{height}+{x}+{y}")
        ctk.CTkLabel(win, text=(f'Time request   ·   {self.admin.credentials[0]}' if EN else f"Ek süre talebi   ·   {self.admin.credentials[0]}"),
                     font=("Segoe UI", 17, "bold")).pack(pady=(13,5))
        for ident, (gaming, minutes, reason) in items:
            card = ctk.CTkFrame(win, fg_color="#1E2038" if gaming else "#152837", corner_radius=20,border_width=1,border_color="#564776" if gaming else "#286559")
            card.pack(fill="x", padx=18, pady=5)
            category = tr("Oyun", 'Gaming') if gaming else tr("Normal kullanım", 'Everyday use')
            ctk.CTkLabel(card, text=(f"{category}   ·   +{minutes} min" if EN else f"{category}   ·   +{minutes} dakika"),
                          text_color="#B7A1FF" if gaming else "#5EE7C3", font=("Segoe UI", 17, "bold")).pack(pady=(8,4))
            body = ctk.CTkTextbox(card, height=81, fg_color="#080F1D", corner_radius=12, wrap="word", font=("Segoe UI",14))
            body.pack(fill="x", padx=12, pady=(0,6))
            body.insert("1.0", reason or tr("Neden belirtilmedi.", 'No reason given.'))
            body.configure(state="disabled")
            field = self.fields[ident] = ctk.CTkEntry(card, height=34, fg_color="#080F1D",border_color="#384967",corner_radius=12,
                placeholder_text=tr("Yanıtın (isteğe bağlı, en fazla 160 karakter)", 'Reply (optional, up to 160 characters)'))
            field.pack(fill="x", padx=12, pady=(0,5))
            if self.drafts.get(ident):
                field.insert(0,self.drafts[ident])
            for action, title, color in (("approve",tr("Kabul et", 'Approve'),"#5EE7C3"),("reject",tr("Reddet", 'Decline'),"#FF9C99")):
                button = ctk.CTkButton(card, text=title, fg_color=color, text_color="#080F1D",
                                       hover_color="#D2D9F1", height=37, corner_radius=14, width=150,
                                       command=lambda i=ident,a=action:self.decide(i,a))
                button.pack(side="left", expand=True, fill="x", padx=10, pady=(4,12))
                self.buttons[ident,action] = button
                if self.sending:
                    button.configure(state="disabled")
        self.hint = ctk.CTkLabel(win, text=tr("X ile kapatırsan talep panelde bekler.", 'Closing with X keeps the request in the panel.'),text_color="#A0ADC5")
        self.hint.pack(pady=4)
        win.lift()
