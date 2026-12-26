import queue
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
            pw = simpledialog.askstring("Yerel ağ yönetimi",
                "Yerel ağdan süre yönetimini açmak için yeni bir yönetici şifresi belirleyin.\n"
                "En az 12 karakter girin. Windows şifrenizi kullanmayın.",
                show="*", parent=app.root)
            if not pw:
                return
            if pw != simpledialog.askstring("Onay", "Şifreyi tekrarlayın.", show="*", parent=app.root):
                raise ValueError("Şifreler eşleşmedi.")
            remote.setup(folder, pw)
        if not app.server:
            app.server = remote.Server(folder, app.bridge.submit)
        if not app.beacon:
            try:
                app.beacon = discovery.Beacon(app.server.auth["code"])
            except OSError:
                if interactive:
                    messagebox.showwarning("PC Guardian", "Otomatik keşif açılamadı. IP ve kodla bağlanın.")
        app.ui.remote.configure(text="Yerel yönetim açık")
        if interactive:
            ips = [ip for ip in socket.gethostbyname_ex(socket.gethostname())[2]
                   if remote.local(ip) and not ip.startswith("127.")]
            simpledialog.askstring("Yönetici paneli için bağlantı bilgileri",
                "Yerel IP    " + (", ".join(ips) or "Ağ bağlantısını kontrol edin") +
                "\nYönetici ekranındaki cihaz koduyla karşılaştırın.",
                initialvalue=app.server.auth["code"], parent=app.root)
    except (OSError, ValueError) as exc:
        messagebox.showerror("Yerel ağ yönetimi", str(exc), parent=app.root)


def clock(seconds):
    h, rest = divmod(int(seconds), 3600)
    return f"{h:02}:{rest//60:02}:{rest%60:02}"


class Admin:
    def __init__(self):
        ctk.set_appearance_mode("dark")
        self.root = ctk.CTk()
        self.root.title("PC Guardian  /  Yönetici")
        self.root.geometry("510x680")
        self.root.configure(fg_color="#0C101B")

        header = ctk.CTkFrame(self.root,fg_color="transparent")
        header.pack(fill="x",padx=24,pady=(16,0))
        brand(header,"PC Guardian")
        label(header,"YÖNETİCİ",13,LILAC,True).pack(side="right")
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
            logging.exception("Yönetici tepsi simgesi oluşturulamadı")
        if not automatic:
            return
        try:
            restored = admin_start.restore(self.saved)
        except admin_start.ERRORS:
            restored = None
        if not restored:
            messagebox.showwarning("PC Guardian", "Otomatik giriş yapılamadı. Yeniden bağlanın.", parent=self.root)
            return
        self.resuming = True
        self.auto_credentials = restored
        self.connect_button.configure(text="Otomatik bağlantıyı durdur", command=self.login)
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
                self.note.configure(text="Otomatik başlangıç ve kayıtlı şifre kaldırıldı.")
            elif self.credentials and messagebox.askyesno(
                    "Windows ile başlat",
                    "Panel bu Windows hesabında oturum açınca başlayıp bağlı cihaza bağlansın mı? "
                    "Şifre Windows Kimlik Bilgisi Yöneticisi’ne kaydedilir. "
                    "Bu oturumu kullananlar yönetici paneline erişebilir.",
                    parent=self.root):
                admin_start.enable(*self.credentials[1:])
                self.note.configure(text="Otomatik başlangıç açık. X paneli tepsiye küçültür.")
        except admin_start.ERRORS as exc:
            messagebox.showerror("PC Guardian", str(exc), parent=self.root)
        if admin_start.enabled():
            self.auto.select()

    def logout(self):
        try:
            if admin_start.enabled():
                if not messagebox.askyesno("Çıkış yap", "Otomatik giriş kapatılacak ve kayıtlı şifre silinecek. Devam edilsin mi?", parent=self.root):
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
        self.root.geometry("510x650")
        self.panel.configure(fg_color=PANEL)
        self.label("Cihaza bağlan", 23)
        self.label("Aynı ağdaki bilgisayarı seç veya bilgilerini gir.", 13, MUTED)
        self.listing = ctk.CTkOptionMenu(self.panel, values=["Cihaz aranıyor…"],
                                         command=self.select, fg_color="#29354B")
        self.listing.pack(fill="x", padx=32, pady=6)
        self.ip = self.field("Yerel IP adresi")
        self.code = self.field("Cihaz kodu")
        self.password = self.field("Yönetici şifresi", True)
        self.connect_button = self.button("Bağlan", lambda: self.call("status"))
        self.button("Cihazları ara", self.scan).configure(fg_color="#AD9AFF")
        self.button("Eşleştirmeyi unut", self.forget).configure(fg_color="#29354B", text_color="white")
        self.note = self.label("", 13, "#FFC270")
        self.populate({})
        self.scan()

    def populate(self, found):
        devices = {**self.saved, **found}
        self.options = {f"{'Kayıtlı' if code in self.saved else 'Yeni'}  ·  {ip}  ·  {code[:8]}":
                        (ip, code) for code, ip in devices.items()}
        names = list(self.options) or ["Elle bağlan"]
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
            messagebox.showwarning("PC Guardian", "Eşleştirme diske kaydedilemedi.", parent=self.root)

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
        self.note.configure(text="Yerel ağda cihaz aranıyor…")
        before = self.ip.get(), self.code.get()

        def complete(found):
            if self.busy or self.credentials:
                return
            if isinstance(found, Exception):
                found = {}
            if before == (self.ip.get(), self.code.get()):
                self.populate(found)
            self.note.configure(text=f"{len(found)} cihaz bulundu." if found else
                                "Keşif yanıtı yok. Kayıtlı cihazı veya IP ve kodu kullanın.")
        self.background(discovery.find, complete)

    def dashboard(self):
        self.generation += 1
        self.clear()
        self.root.minsize(850,590)
        self.root.geometry("930x615")
        self.panel.configure(fg_color=BG)
        top = ctk.CTkFrame(self.panel,fg_color="transparent")
        top.pack(fill="x",pady=(0,10))
        self.auto = ctk.CTkSwitch(top,text="Windows ile başlat ve otomatik bağlan",
                                  progress_color="#21796C",command=self.toggle_auto)
        self.auto.pack(side="right")
        if admin_start.enabled():
            self.auto.select()
        self.connection = label(top,"Bağlanıyor…",14,MINT,True)
        self.connection.pack(side="left")
        self.snapshot = None
        body = ctk.CTkFrame(self.panel,fg_color="transparent")
        body.pack(fill="both",expand=True)
        body.grid_columnconfigure((0,1),weight=1,uniform="column")
        body.grid_rowconfigure(0,weight=1)
        left,right = [ctk.CTkFrame(body,fg_color=PANEL,corner_radius=20,
                                   border_width=1,border_color=EDGE) for _ in range(2)]
        left.grid(row=0,column=0,sticky="nsew",padx=(0,8))
        right.grid(row=0,column=1,sticky="nsew",padx=(8,0))
        self.mode = ctk.CTkSegmentedButton(left,values=["Normal kullanım","Oyun"],
                    command=self.switch,height=38,selected_color="#22635D",fg_color=BG,
                    unselected_color=BG,unselected_hover_color=EDGE,selected_hover_color="#386682")
        self.mode.pack(fill="x",padx=22,pady=(22,12))
        self.mode.set("Normal kullanım")
        label(left,"KALAN SÜRE",12,MUTED,True).pack()
        self.timer = label(left,"--:--:--",48,MINT,True,"Consolas")
        self.timer.pack()
        self.bar = ctk.CTkProgressBar(left,height=7,fg_color=EDGE,progress_color=MINT)
        self.bar.pack(fill="x",padx=38,pady=14)
        self.bar.set(0)
        self.bar_target = 0
        self.details = label(left,"",14,TEXT)
        self.details.pack(pady=(4,8))
        label(left,"EK SÜRE TALEBİ",12,MUTED,True).pack(side="top",expand=True)
        label(right,"Süre ayarları",20,TEXT,True).pack(anchor="w",padx=26,pady=(20,5))
        label(right,"Hızlı ekleme  ·  Yalnızca bugün",14,MUTED).pack(anchor="w",padx=26)
        decisions = ctk.CTkFrame(left, fg_color="transparent")
        decisions.pack(fill="x", padx=18, pady=(4,24))
        self.ask = ctk.CTkButton(decisions, text="Bekleyen talep yok", height=38,
                                 text_color="#0C101B", fg_color="#54E4C1",
                                 command=lambda: self.answer("approve"))
        self.ask.pack(side="left", expand=True, fill="x")
        self.messages = ctk.CTkButton(decisions, text="Mesaj", width=70, height=38,
                                      fg_color="#493B79", state="disabled",
                                      command=lambda: self.requests.reopen(self.current_ident))
        self.messages.pack(side="left", padx=(8,0))
        self.reject = ctk.CTkButton(decisions, text="Reddet", width=78, height=38, state="disabled",
                                    fg_color="#983F54", command=lambda: self.answer("reject"))
        self.reject.pack(side="right", padx=(8,0))
        self.ask.configure(state="disabled")
        self.requested = 0
        row = ctk.CTkFrame(right, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(6,14))
        for n in (15, 30, 60):
            ctk.CTkButton(row, text=f"+{n} dk", width=100, height=37, fg_color="#493B79",
                          hover_color="#60519A", command=lambda n=n: self.call("add", n)).pack(
                              side="left", expand=True, fill="x", padx=4)
        self.minutes = self.field("Dakika girin  ·  1 – 1440", parent=right)
        adjust = ctk.CTkFrame(right, fg_color="transparent")
        adjust.pack(fill="x", padx=26, pady=5)
        ctk.CTkButton(adjust, text="+  Bugüne ekle", height=38, fg_color="#54E4C1",
                      text_color="#0C101B", hover_color="#44C6AA",
                      command=lambda: self.call("add")).pack(side="left",fill="x",expand=True)
        self.subtract = ctk.CTkButton(adjust, text="−  Bugünden düş", height=38, fg_color="#983F54",
                                      hover_color="#783046", command=lambda: self.call("subtract"))
        self.subtract.pack(side="right",fill="x",expand=True,padx=(8,0))
        ctk.CTkFrame(right,height=1,fg_color=EDGE).pack(fill="x",padx=26,pady=(15,8))
        label(right,"Kalıcı değişiklik  ·  Her gün",14,MUTED).pack(anchor="w",padx=26)
        ctk.CTkButton(right,text="Günlük limiti değiştir",height=38,fg_color="#283855",
                      command=lambda: self.call("limit")).pack(fill="x",padx=26,pady=8)
        footer = ctk.CTkFrame(self.panel, fg_color="transparent")
        footer.pack(fill="x", pady=(14,0))
        ctk.CTkButton(footer, text="Kullanım geçmişi", command=lambda: self.monitor.show(),
                      fg_color="#29354B", height=36).pack(side="left", expand=True, fill="x")
        ctk.CTkButton(footer, text="Çıkış yap", command=self.logout, width=105,
                      fg_color="#29354B", height=36).pack(side="right", padx=(8,0))
        self.note = label(self.panel,"",13,MUTED)
        self.note.pack(pady=(4,0))
        generation = self.generation

        def check_timeout():
            if generation == self.generation:
                if self.monitor and not self.monitor.offline and time.monotonic()-self.monitor.last >= 5:
                    self.monitor.lost()
                    self.connection.configure(text="●  Çevrimdışı · Yanıt bekleniyor", text_color="#FF8493")
                    self.bar_run = None
                    self.bar.set(0)
                    self.timer.configure(text="--:--:--")
                    self.details.configure(text="Güncel veri alınamadı")
                    self.requests.sync({})
                    self.messages.configure(state="disabled")
                    self.reject.configure(state="disabled")
                    self.snapshot = None
                    self.ask.configure(state="disabled", text="Talep bilgisi yok")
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
        gaming = self.mode.get() == "Oyun"
        data = self.snapshot.get("game") if gaming else self.snapshot
        if data is None:
            self.timer.configure(text="--:--:--")
            self.details.configure(text="Diğer bilgisayarı 1.0.0 sürümüne güncelleyin.")
            self.messages.configure(state="disabled")
            self.reject.configure(state="disabled")
            self.ask.configure(state="disabled", text="Oyun süresi desteklenmiyor")
            return
        other = self.snapshot if gaming else self.snapshot.get("game")
        other_name = "Normal" if gaming else "Oyun"
        if other:
            hint = " · Talep var" if other.get("requested") else ""
            self.connection.configure(text=f"● Bağlı   ·   {other_name} kalan {clock(other['remaining'])}{hint}")
        if gaming and data.get("grace"):
            self.connection.configure(text=f"● Bağlı   ·   Kaydetme süresi {clock(data['grace'])}")
        self.timer.configure(text=clock(data["remaining"]))
        self.animate_bar(data["remaining"]/max(1,data["used"]+data["remaining"]),gaming)
        day = data.get("day", "")
        deducted = data.get("deducted", 0)
        minus = f"Kesinti  {clock(deducted)}" if deducted else "Kesinti yok"
        self.details.configure(text=f"Günlük {data['base']} dk     ·     Ek {data['bonus']:g} dk\n{minus}\n"
                               f"{day}   ·   Kullanılan {clock(data['used'])}")
        self.subtract.configure(state="normal" if day and data["remaining"] else "disabled")
        self.requested = data.get("requested", 0)
        self.current_ident = data.get("request_id")
        self.messages.configure(state="normal" if self.requested and self.current_ident else "disabled")
        self.reject.configure(state="normal" if self.requested and self.current_ident else "disabled")
        self.ask.configure(text=f"{self.requested} dk talebini onayla" if self.requested else "Bekleyen talep yok",
                           state="normal" if self.requested else "disabled")

    def answer(self, action):
        if self.current_ident:
            self.requests.decide(self.current_ident, action)
        elif action == "approve":
            self.call("add", self.requested)

    def call(self, action, amount=None, gaming=None, ident=None, reply=""):
        if gaming is None:
            gaming = bool(self.credentials and self.mode.get() == "Oyun")
        if action != "status" and gaming and not (self.snapshot or {}).get("game"):
            self.note.configure(text="Oyun verisi bulunamadı.")
            return
        command = "game_" + action if gaming and action != "status" else action
        if action == "subtract":
            current = (self.snapshot or {}).get("game") if gaming else self.snapshot
            if not current or not current.get("day") or not current["remaining"]:
                self.note.configure(text="Güncel süre yok. İki cihazda da 1.7.0 kullanın.")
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
                self.note.configure(text="Yerel IP, 32 karakterli cihaz kodu ve şifre gerekli.")
                return
            if code not in self.saved and not messagebox.askyesno(
                    "Cihazı eşleştir", f"{host}\n{code}\n\nDiğer bilgisayardaki kodla tamamen aynı mı?",
                    default="no", parent=self.root):
                return
        minutes = 0
        if action != "status":
            try:
                minutes = int(self.minutes.get()) if amount is None else amount
                if not 1 <= minutes <= 1440:
                    raise ValueError()
            except ValueError:
                self.note.configure(text="1–1440 arasında tam dakika girin.")
                return
            if self.busy:
                if self.busy == "status":
                    self.pending = (action, minutes, gaming, ident, reply)
                return
        self.busy = action
        if not self.credentials or action != "status":
            self.note.configure(text="İşleniyor…")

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
                        self.note.configure(text="Cihaz çevrimdışı. 10 saniye sonra tekrar denenecek.")
                        def retry():
                            if generation == self.generation and self.resuming:
                                self.call("status")
                        self.root.after(10000, retry)
                        return
                    self.resuming = False
                    self.auto_credentials = None
                    self.connect_button.configure(text="Bağlan", command=lambda: self.call("status"))
                    self.root.deiconify()
                if self.credentials:
                    if action == "status" or isinstance(result, OSError):
                        self.monitor.lost()
                    self.requests.sync({})
                    self.messages.configure(state="disabled")
                    self.reject.configure(state="disabled")
                    self.snapshot = None
                    self.connection.configure(text="●  Çevrimdışı  ·  " + host, text_color="#FF8493")
                    self.bar_run = None
                    self.bar.set(0)
                    self.timer.configure(text="--:--:--")
                    self.details.configure(text="Güncel veri alınamadı")
                    self.ask.configure(state="disabled", text="Talep bilgisi yok")
                self.note.configure(text=str(result) if isinstance(result, ValueError) else
                                    "Bağlantı yok. Yeniden eklemeden önce süreyi kontrol edin.")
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
            self.connection.configure(text="●  Bağlı  ·  " + address, text_color="#54E4C1")
            self.snapshot = data
            self.requests.sync(data)
            self.render()
            if action in ("add","limit","subtract"):
                self.minutes.delete(0, "end")
            label = "Oyun" if gaming else "Normal"
            self.note.configure(text={"status": "Her 2 saniyede güncellenir.",
                                      "subtract": f"{label} · Bugünden {clock(data.get('removed') or 0)} düşüldü.",
                                      "approve": f"{label} · {minutes} dk kabul edildi.",
                                      "reject": f"{label} · Talep reddedildi.",
                                      "add": f"{label} · Bugüne {minutes} dk eklendi.",
                                      "limit": f"{label} · Günlük limit {minutes} dk oldu."}[action])
            if data.get("stale"):
                self.note.configure(text="Talep değişti. Önceki yanıt uygulanmadı.")
            if data.get("day_changed"):
                self.note.configure(text="Gün değişti. Kesinti uygulanmadı.")
            if pending and (pending[0] == "subtract" or not pending[3] or pending[3] in self.requests.active):
                self.call(*pending)
        self.background(task, finish)
