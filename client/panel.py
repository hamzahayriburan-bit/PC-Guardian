import language
from language import EN, tr
import queue
import updates
import approvals
from interface import BG, PANEL, MINT, LILAC, MUTED, EDGE, TEXT, brand, label
import admin_start
import tray
import logging
import monitor
import time
import discovery
import socket
import threading
from tkinter import messagebox, simpledialog

import customtkinter as ctk
import remote
import tracker


def connect_device(app, interactive=False):
    folder = tracker.DATA_DIR
    try:
        if not (folder / "remote.json").exists():
            if not interactive:
                return
            pw = simpledialog.askstring(tr("Yerel ağ yönetimi", 'Local network management'),
                tr("Yerel ağdan süre yönetimini açmak için yeni bir yönetici şifresi belirleyin.\n"
                "En az 12 karakter girin. Windows şifrenizi kullanmayın.", 'Set a new administrator password for local network management.\nUse at least 12 characters. Do not use your Windows password.'),
                show="*", parent=app.root)
            if not pw:
                return
            if pw != simpledialog.askstring(tr("Onay", 'Confirm'), tr("Şifreyi tekrarlayın.", 'Repeat the password.'), show="*", parent=app.root):
                raise ValueError(tr("Şifreler eşleşmedi.", 'Passwords do not match.'))
            remote.setup(folder, pw)
        if not app.server:
            app.server = remote.Server(folder, app.bridge.submit)
        if not app.beacon:
            try:
                app.beacon = discovery.Beacon(app.server.auth["code"])
            except OSError:
                if interactive:
                    messagebox.showwarning("PC Guardian", tr("Otomatik keşif açılamadı. IP ve kodla bağlanın.", 'Discovery unavailable. Use the IP and code.'))
        app.ui.remote.configure(text=tr("Yerel yönetim açık", 'Remote access on'))
        if interactive:
            ips = [ip for ip in socket.gethostbyname_ex(socket.gethostname())[2]
                   if remote.local(ip) and not ip.startswith("127.")]
            view = getattr(app, "desktop", None)
            if view and view.visible:
                import json
                view.core.PostWebMessageAsJson(json.dumps(dict(pairing=app.server.auth["code"], ips=ips)))
                return
            simpledialog.askstring(tr("Yönetici paneli için bağlantı bilgileri", 'Connection details for the admin panel'),
                tr("Yerel IP    ", 'Local IP    ') + (", ".join(ips) or tr("Ağ bağlantısını kontrol edin", 'Check your network connection')) +
                tr("\nYönetici ekranındaki cihaz koduyla karşılaştırın.", '\nCompare with the device code on the admin screen.'),
                initialvalue=app.server.auth["code"], parent=app.root)
    except (OSError, ValueError) as exc:
        messagebox.showerror(tr("Yerel ağ yönetimi", 'Local network management'), str(exc), parent=app.root)


def clock(seconds):
    h, rest = divmod(int(seconds), 3600)
    return f"{h:02}:{rest//60:02}:{rest%60:02}"


class Admin:
    def __init__(self):
        ctk.set_appearance_mode("dark")
        self.root = ctk.CTk()
        self.root.title(tr("PC Guardian  /  Yönetici", 'PC Guardian  /  Admin'))
        self.root.geometry("590x680")
        self.root.configure(fg_color=BG)

        header = ctk.CTkFrame(self.root,fg_color="transparent")
        header.pack(fill="x",padx=24,pady=(16,0))
        brand(header,"PC Guardian")
        self.language_button = language.button(header)
        self.update_button = updates.button(header)
        label(header,tr("YÖNETİCİ", 'ADMIN'),13,LILAC,True).pack(side="right")
        self.requests = approvals.Requests(self)
        self.monitor = None
        self.tray = None
        self.resuming = False
        self.root.protocol("WM_DELETE_WINDOW", self.minimize)
        self.busy = False
        self.credentials = None
        self.panel = ctk.CTkFrame(self.root, fg_color="#151C2B", corner_radius=20)
        self.panel.pack(fill="both", expand=True, padx=24, pady=(14,20))
        self.saved = discovery.load(tracker.DATA_DIR)
        self.generation = 0
        self.login()

    def start_desktop(self, image, automatic):
        try:
            self.tray = tray.Tray(self, image, admin=True)
        except Exception:
            logging.exception(tr("Yönetici tepsi simgesi oluşturulamadı", 'Could not create the admin tray icon'))
        if not automatic:
            return
        try:
            restored = admin_start.restore(self.saved)
        except admin_start.ERRORS:
            restored = None
        if not restored:
            messagebox.showwarning("PC Guardian", tr("Otomatik giriş yapılamadı. Yeniden bağlanın.", 'Automatic login failed. Connect again.'), parent=self.root)
            return
        self.resuming = True
        self.auto_credentials = restored
        self.connect_button.configure(text=tr("Otomatik bağlantıyı durdur", 'Stop reconnecting'), command=self.login)
        self.call("status")
        if self.tray:
            self.root.after(700, lambda: self.minimize() if self.resuming else None)

    def minimize(self):
        if self.monitor and self.monitor.window and self.monitor.window.winfo_exists():
            self.monitor.window.destroy()
        if self.tray:
            self.tray.minimize()
        else:
            self.root.iconify()

    def exit_requested(self):
        if self.monitor:
            self.monitor.close()
        if self.tray:
            self.tray.stop()
        self.root.destroy()
        return True

    def toggle_auto(self):
        self.auto.deselect()
        try:
            if admin_start.enabled():
                admin_start.disable()
                self.note.configure(text=tr("Otomatik başlangıç ve kayıtlı şifre kaldırıldı.", 'Startup disabled and saved password removed.'))
            elif self.credentials and messagebox.askyesno(
                    tr("Windows ile başlat", 'Start with Windows'),
                    tr("Panel bu Windows hesabında oturum açınca başlayıp bağlı cihaza bağlansın mı? "
                    "Şifre Windows Kimlik Bilgisi Yöneticisi’ne kaydedilir. "
                    "Bu oturumu kullananlar yönetici paneline erişebilir.", 'Start this panel when you sign in to Windows and connect to the paired PC? The password will be saved in Windows Credential Manager. Anyone using this session can access the panel.'),
                    parent=self.root):
                admin_start.enable(*self.credentials[1:])
                if not admin_start.enabled():
                    raise OSError(tr("Başlangıç kaydı doğrulanamadı.", 'Could not verify the startup entry.'))
                self.note.configure(text=tr("Otomatik başlangıç açık. X paneli tepsiye küçültür.", 'Startup enabled. X minimizes the panel to the tray.'))
        except admin_start.ERRORS as exc:
            messagebox.showerror("PC Guardian", str(exc), parent=self.root)
        if admin_start.enabled():
            self.auto.select()

    def logout(self):
        try:
            if admin_start.enabled():
                if not messagebox.askyesno(tr("Çıkış yap", 'Sign out'), tr("Otomatik giriş kapatılacak ve kayıtlı şifre silinecek. Devam edilsin mi?", 'Disable automatic login and delete the saved password?'), parent=self.root):
                    return
                admin_start.disable()
        except admin_start.ERRORS as exc:
            messagebox.showerror("PC Guardian", str(exc), parent=self.root)
            return
        self.login()

    def label(self, text, size=15, color="#F2F6FF"):
        w = ctk.CTkLabel(self.panel, text=text, font=("Segoe UI", size, "bold"),
                         text_color=color, wraplength=390)
        w.pack(pady=5)
        return w

    def field(self, hint, secret=False, parent=None):
        w = ctk.CTkEntry(parent or self.panel, height=41, placeholder_text=hint, fg_color=BG, border_color=EDGE,
                         show="*" if secret else "", corner_radius=10)
        w.pack(fill="x", padx=32, pady=6)
        return w

    def button(self, text, fn):
        w = ctk.CTkButton(self.panel, text=text, command=fn, height=38, corner_radius=10,
                          fg_color="#54E4C1", hover_color="#44C6AA", text_color="#0C101B",
                          font=("Segoe UI", 14, "bold"))
        w.pack(fill="x", padx=32, pady=5)
        return w

    def clear(self):
        for widget in self.panel.winfo_children():
            widget.destroy()


    def login(self):
        self.requests.sync({})
        if self.monitor:
            self.monitor.close()
            self.monitor = None
        self.generation += 1
        self.clear()
        self.credentials = None
        self.auto_credentials = None
        self.resuming = False
        self.busy = False
        self.pending = None
        self.root.minsize(470,610)
        if not getattr(self, "desktop", None):
            self.root.geometry("590x650")
        self.panel.configure(fg_color=PANEL)
        self.label(tr("Cihaza bağlan", 'Connect a device'), 23)
        self.label(tr("Aynı ağdaki bilgisayarı seç veya bilgilerini gir.", 'Choose a computer on your network or enter its details.'), 13, MUTED)
        self.listing = ctk.CTkOptionMenu(self.panel, values=[tr("Cihaz aranıyor…", 'Searching…')],
                                         command=self.select, fg_color="#29354B")
        self.listing.pack(fill="x", padx=32, pady=6)
        self.ip = self.field(tr("Yerel IP adresi", 'Local IP address'))
        self.code = self.field(tr("Cihaz kodu", 'Device code'))
        self.password = self.field(tr("Yönetici şifresi", 'Administrator password'), True)
        self.connect_button = self.button(tr("Bağlan", 'Connect'), lambda: self.call("status"))
        self.button(tr("Cihazları ara", 'Find devices'), self.scan).configure(fg_color="#AD9AFF")
        self.button(tr("Eşleştirmeyi unut", 'Forget pairing'), self.forget).configure(fg_color="#29354B", text_color="white")
        self.note = self.label("", 13, "#FFC270")
        self.populate({})
        self.scan()

    def populate(self, found):
        devices = {**self.saved, **found}
        self.options = {(f"{('Saved' if code in self.saved else 'New')}  ·  {ip}  ·  {code[:8]}" if EN else f"{'Kayıtlı' if code in self.saved else 'Yeni'}  ·  {ip}  ·  {code[:8]}"):
                        (ip, code) for code, ip in devices.items()}
        names = list(self.options) or [tr("Elle bağlan", 'Connect manually')]
        self.listing.configure(values=names)
        self.listing.set(names[0])
        self.select(names[0])

    def select(self, name):
        for entry, value in zip((self.ip, self.code), self.options.get(name, ("", ""))):
            entry.delete(0, "end")
            entry.insert(0, value)

    def forget(self):
        code = self.code.get().strip()
        if code in self.saved:
            try:
                auto = admin_start.restore(self.saved)
                if auto and auto[1] == code:
                    admin_start.disable()
            except admin_start.ERRORS as exc:
                messagebox.showerror("PC Guardian", str(exc), parent=self.root)
                return
            del self.saved[code]
            self.persist()
            self.populate({})
            self.password.delete(0, "end")

    def persist(self):
        try:
            discovery.save(tracker.DATA_DIR, self.saved)
        except OSError:
            messagebox.showwarning("PC Guardian", tr("Eşleştirme diske kaydedilemedi.", 'Could not save pairing.'), parent=self.root)

    def background(self, task, done):
        generation = self.generation
        output = queue.Queue()

        def worker():
            try:
                output.put(task())
            except Exception as exc:
                output.put(exc)

        def poll():
            if generation != self.generation:
                return
            if output.empty():
                self.root.after(60, poll)
            else:
                done(output.get())
        threading.Thread(target=worker, daemon=True).start()
        poll()

    def scan(self):
        if self.busy:
            return
        self.note.configure(text=tr("Yerel ağda cihaz aranıyor…", 'Searching the local network…'))
        before = self.ip.get(), self.code.get()

        def complete(found):
            if self.busy or self.credentials:
                return
            if isinstance(found, Exception):
                found = {}
            if before == (self.ip.get(), self.code.get()):
                self.populate(found)
            self.note.configure(text=(f'Devices found: {len(found)}' if EN else f"{len(found)} cihaz bulundu.") if found else
                                tr("Keşif yanıtı yok. Kayıtlı cihazı veya IP ve kodu kullanın.", 'No response. Use a saved device or enter the IP and code.'))
        self.background(discovery.find, complete)

    def dashboard(self):
        self.generation += 1
        self.clear()
        self.root.minsize(865,615)
        if not getattr(self, "desktop", None):
            self.root.geometry("970x670")
        self.panel.configure(fg_color=BG)
        top = ctk.CTkFrame(self.panel,fg_color="transparent")
        top.pack(fill="x",pady=(0,10))
        self.auto = ctk.CTkSwitch(top,text=tr("Windows ile başlat ve otomatik bağlan", 'Start with Windows and reconnect'),
                                  progress_color="#21796C",command=self.toggle_auto)
        self.auto.pack(side="right")
        if admin_start.enabled():
            self.auto.select()
        self.connection = label(top,tr("Bağlanıyor…", 'Connecting…'),14,MINT,True)
        self.connection.pack(side="left")
        self.snapshot = None
        body = ctk.CTkFrame(self.panel,fg_color="transparent")
        body.pack(fill="both",expand=True)
        body.grid_columnconfigure((0,1),weight=1,uniform="column")
        body.grid_rowconfigure(0,weight=1)
        left,right = [ctk.CTkFrame(body,fg_color=PANEL,corner_radius=20,
                                   border_width=1,border_color=EDGE) for _ in range(2)]
        left.configure(fg_color="#101F31")
        left.grid(row=0,column=0,sticky="nsew",padx=(0,8))
        right.grid(row=0,column=1,sticky="nsew",padx=(8,0))
        self.mode = ctk.CTkSegmentedButton(left,values=[tr("Normal kullanım", 'Everyday use'),tr("Oyun", 'Gaming')],
                    command=self.switch,height=42,corner_radius=13,selected_color="#22635D",fg_color=BG,
                    unselected_color=BG,unselected_hover_color=EDGE,selected_hover_color="#386682")
        self.mode.pack(fill="x",padx=22,pady=(22,12))
        self.mode.set(tr("Normal kullanım", 'Everyday use'))
        label(left,tr("KALAN SÜRE", 'TIME LEFT'),12,MUTED,True).pack()
        self.timer = label(left,"--:--:--",54,MINT,True,"Consolas")
        self.timer.pack()
        self.bar = ctk.CTkProgressBar(left,height=10,fg_color=EDGE,progress_color=MINT)
        self.bar.pack(fill="x",padx=38,pady=14)
        self.bar.set(0)
        self.bar_target = 0
        self.details = label(left,"",14,TEXT)
        self.details.configure(fg_color=BG,corner_radius=14,height=84,width=325)
        self.details.pack(pady=(4,8))
        label(left,tr("EK SÜRE TALEBİ", 'TIME REQUEST'),12,MUTED,True).pack(side="top",expand=True)
        self.settings_title = label(right,tr("Normal kullanım", 'Everyday use'),21,MINT,True)
        self.settings_title.pack(anchor="w",padx=26,pady=(20,5))
        label(right,tr("Hızlı ekleme  ·  Yalnızca bugün", 'Quick add  ·  Today only'),14,MUTED).pack(anchor="w",padx=26)
        decisions = ctk.CTkFrame(left, fg_color="transparent")
        decisions.pack(fill="x", padx=18, pady=(4,24))
        self.ask = ctk.CTkButton(decisions, text=tr("Bekleyen talep yok", 'No pending requests'), height=38,
                                 text_color="#0C101B", fg_color="#54E4C1",
                                 command=lambda: self.answer("approve"))
        self.ask.pack(side="left", expand=True, fill="x")
        self.messages = ctk.CTkButton(decisions, text=tr("Mesaj", 'Message'), width=70, height=38,
                                      fg_color="#493B79", state="disabled",
                                      command=lambda: self.requests.reopen(self.current_ident))
        self.messages.pack(side="left", padx=(8,0))
        self.reject = ctk.CTkButton(decisions, text=tr("Reddet", 'Decline'), width=78, height=38, state="disabled",
                                    fg_color="#983F54", command=lambda: self.answer("reject"))
        self.reject.pack(side="right", padx=(8,0))
        self.ask.configure(state="disabled")
        self.requested = 0
        row = ctk.CTkFrame(right, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(6,14))
        for n in (15, 30, 60):
            ctk.CTkButton(row, text=(f"+{n} min" if EN else f"+{n} dk"), width=100, height=44, corner_radius=13, font=("Segoe UI",15,"bold"), fg_color="#393361",
                          hover_color="#60519A", command=lambda n=n: self.call("add", n)).pack(
                              side="left", expand=True, fill="x", padx=4)
        self.minutes = self.field(tr("Dakika girin  ·  1 – 1440", 'Enter minutes  ·  1 – 1440'), parent=right)
        adjust = ctk.CTkFrame(right, fg_color="transparent")
        adjust.pack(fill="x", padx=26, pady=5)
        ctk.CTkButton(adjust, text=tr("+  Bugüne ekle", '+  Add today'), height=38, fg_color="#54E4C1",
                      text_color="#0C101B", hover_color="#44C6AA",
                      command=lambda: self.call("add")).pack(side="left",fill="x",expand=True)
        self.subtract = ctk.CTkButton(adjust, text=tr("−  Bugünden düş", '−  Deduct today'), height=38, fg_color="#983F54",
                                      hover_color="#783046", command=lambda: self.call("subtract"))
        self.subtract.pack(side="right",fill="x",expand=True,padx=(8,0))
        ctk.CTkFrame(right,height=1,fg_color=EDGE).pack(fill="x",padx=26,pady=(15,8))
        label(right,tr("Kalıcı değişiklik  ·  Her gün", 'Recurring change  ·  Every day'),14,MUTED).pack(anchor="w",padx=26)
        ctk.CTkButton(right,text=tr("Günlük limiti değiştir", 'Change daily limit'),height=38,fg_color="#283855",
                      command=lambda: self.call("limit")).pack(fill="x",padx=26,pady=8)
        label(right,tr("Bugünkü ek süre ve kesintiler gece 00.00’da sıfırlanır.", 'Extra time and deductions reset at midnight.'),12,MUTED).pack(pady=4)
        footer = ctk.CTkFrame(self.panel, fg_color="transparent")
        footer.pack(fill="x", pady=(14,0))
        ctk.CTkButton(footer, text=tr("Kullanım geçmişi", 'Usage history'), command=lambda: self.monitor.show(),
                      fg_color="#29354B", height=36).pack(side="left", expand=True, fill="x")
        ctk.CTkButton(footer, text=tr("Çıkış yap", 'Sign out'), command=self.logout, width=105,
                      fg_color="#29354B", height=36).pack(side="right", padx=(8,0))
        self.note = label(self.panel,"",13,MUTED)
        self.note.pack(pady=(4,0))
        generation = self.generation

        def check_timeout():
            if generation == self.generation:
                if self.monitor and not self.monitor.offline and time.monotonic()-self.monitor.last >= 5:
                    self.monitor.lost()
                    self.connection.configure(text=tr("●  Çevrimdışı · Yanıt bekleniyor", '●  Offline · Waiting for response'), text_color="#FF8493")
                    self.bar_run = None
                    self.bar.set(0)
                    self.timer.configure(text="--:--:--")
                    self.details.configure(text=tr("Güncel veri alınamadı", 'No current data'))
                    self.requests.sync({})
                    self.messages.configure(state="disabled")
                    self.reject.configure(state="disabled")
                    self.snapshot = None
                    self.ask.configure(state="disabled", text=tr("Talep bilgisi yok", 'No request details'))
                self.root.after(500, check_timeout)

        self.root.after(500, check_timeout)

        def refresh():
            if generation == self.generation:
                self.call("status")
                self.root.after(2000, refresh)
        self.root.after(2000, refresh)

    def animate_bar(self, fraction, gaming):
        accent = LILAC if gaming else MINT
        self.timer.configure(text_color=accent if fraction else "#FF8493")
        self.mode.configure(selected_color="#58459F" if gaming else "#22635D")
        self.bar.configure(progress_color=accent)
        self.bar_target = fraction
        origin = self.bar.get()
        started = time.monotonic()
        self.bar_run = token = object()

        def frame():
            if self.bar_run is not token or not self.bar.winfo_exists():
                return
            t = min(1,(time.monotonic()-started)/.36)
            self.bar.set(origin + (fraction-origin)*(1-(1-t)**3))
            if t<1:
                self.bar.after(20,frame)
        if abs(origin-fraction)<.005:
            self.bar.set(fraction)
        else:
            frame()

    def switch(self, _):
        self.minutes.delete(0, "end")
        self.note.configure(text="")
        self.render()

    def render(self):
        if self.snapshot is None:
            return
        gaming = self.mode.get() == tr("Oyun", 'Gaming')
        self.settings_title.configure(text=tr("Oyun süresi", 'Game time') if gaming else tr("Normal kullanım", 'Everyday use'), text_color=LILAC if gaming else MINT)
        self.mode.configure(selected_color="#5B469D" if gaming else "#22635D")
        data = self.snapshot.get("game") if gaming else self.snapshot
        if data is None:
            self.timer.configure(text="--:--:--")
            self.details.configure(text=tr("Diğer bilgisayarı 1.0.0 sürümüne güncelleyin.", 'Update the other PC to version 1.0.0.'))
            self.messages.configure(state="disabled")
            self.reject.configure(state="disabled")
            self.ask.configure(state="disabled", text=tr("Oyun süresi desteklenmiyor", 'Game time unsupported'))
            return
        other = self.snapshot if gaming else self.snapshot.get("game")
        other_name = tr("Normal", 'Everyday') if gaming else tr("Oyun", 'Gaming')
        if other:
            hint = tr(" · Talep var", ' · Pending request') if other.get("requested") else ""
            self.connection.configure(text=(f"● Connected   ·   {other_name} left {clock(other['remaining'])}{hint}" if EN else f"● Bağlı   ·   {other_name} kalan {clock(other['remaining'])}{hint}"))
        if gaming and data.get("grace"):
            self.connection.configure(text=(f"● Connected   ·   Save time {clock(data['grace'])}" if EN else f"● Bağlı   ·   Kaydetme süresi {clock(data['grace'])}"))
        self.timer.configure(text=clock(data["remaining"]))
        self.animate_bar(data["remaining"]/max(1,data["used"]+data["remaining"]),gaming)
        day = data.get("day", "")
        deducted = data.get("deducted", 0)
        minus = (f"Deducted  {clock(deducted)}" if EN else f"Kesinti  {clock(deducted)}") if deducted else tr("Kesinti yok", 'No deductions')
        self.details.configure(text=(f"Daily {data['base']} min     ·     Extra {data['bonus']:g} min\n{minus}\n{day}   ·   Used {clock(data['used'])}" if EN else f"Günlük {data['base']} dk     ·     Ek {data['bonus']:g} dk\n{minus}\n"
                               f"{day}   ·   Kullanılan {clock(data['used'])}"))
        self.subtract.configure(state="normal" if day and data["remaining"] else "disabled")
        self.requested = data.get("requested", 0)
        self.current_ident = data.get("request_id")
        self.messages.configure(state="normal" if self.requested and self.current_ident else "disabled")
        self.reject.configure(state="normal" if self.requested and self.current_ident else "disabled")
        self.ask.configure(text=(f'Approve {self.requested} min' if EN else f"{self.requested} dk talebini onayla") if self.requested else tr("Bekleyen talep yok", 'No pending requests'),
                           state="normal" if self.requested else "disabled")

    def answer(self, action):
        if self.current_ident:
            self.requests.decide(self.current_ident, action)
        elif action == "approve":
            self.call("add", self.requested)

    def call(self, action, amount=None, gaming=None, ident=None, reply=""):
        if gaming is None:
            gaming = bool(self.credentials and self.mode.get() == tr("Oyun", 'Gaming'))
        if action != "status" and gaming and not (self.snapshot or {}).get("game"):
            self.note.configure(text=tr("Oyun verisi bulunamadı.", 'No game data.'))
            return
        command = "game_" + action if gaming and action != "status" else action
        if action == "subtract":
            current = (self.snapshot or {}).get("game") if gaming else self.snapshot
            if not current or not current.get("day") or not current["remaining"]:
                self.note.configure(text=tr("Güncel süre yok. İki cihazda da 1.7.0 veya üstünü kullanın.", 'No current balance. Use 1.7.0 or later on both PCs.'))
                return
            ident = ident or current["day"]
        if ident:
            command += ":" + ident
        if self.busy and (action == "status" or self.pending or self.busy != "status"):
            return
        credentials = self.credentials or self.auto_credentials or (self.ip.get().strip(), self.code.get().strip().lower(), self.password.get())
        host, code, password = credentials
        if not self.credentials:
            if not discovery.valid(host, code) or not password:
                self.note.configure(text=tr("Yerel IP, 32 karakterli cihaz kodu ve şifre gerekli.", 'Enter a local IP, 32-character device code and password.'))
                return
            if code not in self.saved and not messagebox.askyesno(
                    tr("Cihazı eşleştir", 'Pair device'), (f'{host}\n{code}\n\nDoes this match the code on the other computer exactly?' if EN else f"{host}\n{code}\n\nDiğer bilgisayardaki kodla tamamen aynı mı?"),
                    default="no", parent=self.root):
                return
        minutes = 0
        if action != "status":
            try:
                minutes = int(self.minutes.get()) if amount is None else amount
                if not 1 <= minutes <= 1440:
                    raise ValueError()
            except ValueError:
                self.note.configure(text=tr("1–1440 arasında tam dakika girin.", 'Enter a whole number from 1 to 1440.'))
                return
            if self.busy:
                if self.busy == "status":
                    self.pending = (action, minutes, gaming, ident, reply)
                return
        self.busy = action
        if not self.credentials or action != "status":
            self.note.configure(text=tr("İşleniyor…", 'Working…'))

        known = code in self.saved
        def task():
            try:
                return host, remote.request(*credentials, command, minutes, reply=reply)
            except (OSError, ValueError):
                if action != "status" or not known or (self.monitor and not self.monitor.offline):
                    raise
                new = discovery.find().get(code)
                if not new or new == host:
                    raise
                return new, remote.request(new, code, password, "status")

        def finish(result):
            self.busy = False
            pending, self.pending = self.pending, None
            if isinstance(result, Exception):
                if self.resuming:
                    if isinstance(result, OSError):
                        generation = self.generation
                        self.note.configure(text=tr("Cihaz çevrimdışı. 10 saniye sonra tekrar denenecek.", 'Device offline. Retrying in 10 seconds.'))
                        def retry():
                            if generation == self.generation and self.resuming:
                                self.call("status")
                        self.root.after(10000, retry)
                        return
                    self.resuming = False
                    self.auto_credentials = None
                    self.connect_button.configure(text=tr("Bağlan", 'Connect'), command=lambda: self.call("status"))
                    self.root.deiconify()
                if self.credentials:
                    if action == "status" or isinstance(result, OSError):
                        self.monitor.lost()
                    self.requests.sync({})
                    self.messages.configure(state="disabled")
                    self.reject.configure(state="disabled")
                    self.snapshot = None
                    self.connection.configure(text=tr("●  Çevrimdışı  ·  ", '●  Offline  ·  ') + host, text_color="#FF8493")
                    self.bar_run = None
                    self.bar.set(0)
                    self.timer.configure(text="--:--:--")
                    self.details.configure(text=tr("Güncel veri alınamadı", 'No current data'))
                    self.ask.configure(state="disabled", text=tr("Talep bilgisi yok", 'No request details'))
                self.note.configure(text=str(result) if isinstance(result, ValueError) else
                                    tr("Bağlantı yok. Yeniden eklemeden önce süreyi kontrol edin.", 'Disconnected. Check the balance before adding more time.'))
                return
            address, data = result
            if not self.credentials:
                self.dashboard()
            self.credentials = (address, code, password)
            if self.resuming:
                self.resuming = False
                self.auto_credentials = None
                self.minimize()
            if not self.monitor:
                self.monitor = monitor.Monitor(self.root, code, address)
            self.monitor.received(address, data)
            if self.saved.get(code) != address:
                self.saved[code] = address
                self.persist()
            self.connection.configure(text=tr("●  Bağlı  ·  ", '●  Connected  ·  ') + address, text_color="#54E4C1")
            self.snapshot = data
            self.requests.sync(data)
            self.render()
            if action in ("add","limit","subtract"):
                self.minutes.delete(0, "end")
            label = tr("Oyun", 'Gaming') if gaming else tr("Normal", 'Everyday')
            self.note.configure(text={"status": tr("Her 2 saniyede güncellenir.", 'Refreshes every 2 seconds.'),
                                      "subtract": (f"{label} · Deducted {clock(data.get('removed') or 0)} today." if EN else f"{label} · Bugünden {clock(data.get('removed') or 0)} düşüldü."),
                                      "approve": (f'{label} · Approved {minutes} min.' if EN else f"{label} · {minutes} dk kabul edildi."),
                                      "reject": (f'{label} · Request declined.' if EN else f"{label} · Talep reddedildi."),
                                      "add": (f'{label} · Added {minutes} min today.' if EN else f"{label} · Bugüne {minutes} dk eklendi."),
                                      "limit": (f'{label} · Daily limit set to {minutes} min.' if EN else f"{label} · Günlük limit {minutes} dk oldu.")}[action])
            if data.get("stale"):
                self.note.configure(text=tr("Talep değişti. Önceki yanıt uygulanmadı.", 'Request changed. Previous response not applied.'))
            if data.get("day_changed"):
                self.note.configure(text=tr("Gün değişti. Kesinti uygulanmadı.", 'Date changed. Deduction not applied.'))
            if pending and (pending[0] == "subtract" or not pending[3] or pending[3] in self.requests.active):
                self.call(*pending)
        self.background(task, finish)
