import math
import time
import tkinter as tk

import customtkinter as ctk


class GuardianInterface:
    BG = "#0C101B"
    PANEL = "#151C2B"
    TEXT = "#F2F6FF"
    MUTED = "#A0ADC5"
    ACCENT = "#AD9AFF"
    GREEN = "#54E4C1"
    ORANGE = "#FFC270"
    RED = "#FF8493"

    def __init__(self, root, config):
        self.root = root
        root.title("PC Guardian")
        root.geometry("900x570")
        root.minsize(840, 550)
        root.configure(fg_color=self.BG)
        header = ctk.CTkFrame(root, fg_color="transparent")
        header.pack(fill="x", padx=32, pady=(24, 20))
        logo = tk.Canvas(header, width=38, height=42, bg=self.BG, highlightthickness=0)
        logo.pack(side="left")
        logo.create_polygon(19,3,35,9,34,24,29,32,19,39,9,32,4,24,3,9,
                            outline=self.GREEN, fill="#123334", width=2)
        logo.create_line(11,20,17,26,27,14, width=3, fill=self.GREEN)
        self.label(header, "PC Guardian", 24).pack(side="left", padx=10)
        self.badge = ctk.CTkLabel(header, corner_radius=16, height=32, width=144,
                                  font=("Segoe UI", 13, "bold"), text="")
        self.exit = ctk.CTkButton(header, text="Çıkış", width=68, fg_color="#25324A")
        self.exit.pack(side="right", padx=(12,0))
        self.badge.pack(side="right")

        body = ctk.CTkFrame(root, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=32)
        body.grid_columnconfigure(0, weight=5, minsize=405)
        body.grid_columnconfigure(1, weight=4, minsize=340)
        body.grid_rowconfigure((0, 1), weight=1, uniform="row")

        dial = self.card(body)
        dial.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 16))
        self.canvas = tk.Canvas(dial, bg=self.PANEL, highlightthickness=0)
        self.canvas.place(relx=.5, rely=.46, relwidth=.92, relheight=.86, anchor="center")
        self.label(dial, "NORMAL KULLANIM", 13, self.MUTED).place(relx=.5, rely=.35, anchor="center")
        self.timer_label = self.label(dial, "--:--:--", 49, face="Consolas")
        self.timer_label.place(relx=.5, rely=.46, anchor="center")
        self.limit = self.label(dial, "", 14, self.MUTED)
        self.limit.place(relx=.5, rely=.56, anchor="center")
        self.status_label = self.label(dial, "", 14)
        self.status_label.place(relx=.5, rely=.92, anchor="center")

        usage = self.card(body)
        usage.grid(row=0, column=1, sticky="nsew", pady=(0, 8))
        self.label(usage, "BUGÜNKÜ NORMAL KULLANIM", 13, self.MUTED).place(relx=.08, rely=.18, anchor="w")
        self.used_label = self.label(usage, "", 32, face="Consolas")
        self.used_label.place(relx=.08, rely=.42, anchor="w")
        self.percent = self.label(usage, "", 16, self.GREEN)
        self.percent.place(relx=.92, rely=.42, anchor="e")
        self.progress = ctk.CTkProgressBar(usage, height=8, fg_color="#29354B",
                                           progress_color=self.GREEN)
        self.progress.set(0)
        self.progress.place(relx=.08, rely=.62, relwidth=.84)
        self.label(usage, "Her gece 00.00’da yenilenir", 13, self.MUTED).place(
            relx=.08, rely=.82, anchor="w")

        games = self.card(body, "#211F39")
        games.grid(row=1, column=1, sticky="nsew", pady=(8, 0))
        self.label(games, "OYUN OTURUMU", 13, self.ACCENT).place(relx=.08, rely=.18, anchor="w")
        self.games = games
        self.pad = tk.Canvas(games, width=60, height=40, bg="#211F39", highlightthickness=0)
        self.pad.place(relx=.92, rely=.20, anchor="e")
        self.pad.create_polygon(4,34,10,5,22,6,38,6,50,5,56,34,47,36,39,25,21,25,13,36,
                                smooth=True, fill="#342F58", outline=self.ACCENT, width=2)
        self.pad.create_line(13,17,23,17, fill=self.TEXT, width=2)
        self.pad.create_line(18,12,18,22, fill=self.TEXT, width=2)
        self.pad.create_oval(37,17,41,21, fill=self.GREEN, outline="", tags="lights")
        self.pad.create_oval(43,12,47,16, fill=self.ACCENT, outline="")
        self.game_name = self.label(games, "", 21)
        self.game_name.place(relx=.08, rely=.39, anchor="w")
        self.session = self.label(games, "", 16, self.ACCENT)
        self.session.place(relx=.08, rely=.6, anchor="w")
        self.game_left = self.label(games, "", 15, self.ACCENT)
        self.game_left.place(
            relx=.08, rely=.82, anchor="w")

        self.remote = ctk.CTkButton(root, text="Uzaktan yönetim", fg_color="#25324A")
        self.remote.pack(side="right", padx=32, pady=10)
        self.ask = ctk.CTkButton(root, text="Ek süre iste", width=115, fg_color="#58459F")
        self.ask.pack(side="right", padx=8, pady=10)
        self.startup = ctk.CTkSwitch(root, text="Windows ile başlat", progress_color="#21796C")
        self.startup.pack(side="right", padx=8, pady=10)
        self.label(root, "PC Guardian    /    v" + config["version"], 12, self.MUTED).pack(
            anchor="w", padx=34, pady=12)
        self.start = time.monotonic()
        self.fraction = 1
        self.color = self.GREEN
        self.last_shape = None
        root.after(20, self.animate)

    def label(self, parent, text, size, color=None, face="Segoe UI"):
        return ctk.CTkLabel(parent, text=text, text_color=color or self.TEXT,
                            font=(face, size, "bold" if size >= 15 else "normal"))

    def card(self, parent, color=None):
        return ctk.CTkFrame(parent, fg_color=color or self.PANEL, corner_radius=20,
                            border_width=1, border_color="#293249")

    def refresh(self, used_fraction, color, game, elapsed):
        self.fraction = 1 - used_fraction
        self.color = color
        self.percent.configure(text=f"%{int(used_fraction * 100)}")
        title = game or "Oyun açık değil"
        if len(title) > 22:
            title = title[:21] + "…"
        self.game_name.configure(text=title)
        self.games.configure(border_color=self.ACCENT if game else "#393653")
        state = {self.GREEN: "Takip aktif", self.ORANGE: "Boşta",
                 self.ACCENT: "Oyun modu", self.RED: "Süre doldu"}[color]
        self.badge.configure(text="●   " + state, text_color=color,
                             fg_color="#292442" if game else "#1C2937")
        self.session.configure(text=f"Geçen süre   {elapsed}" if game else "Oyun sayacı beklemede")

    def animate(self):
        c = self.canvas
        age = time.monotonic() - self.start
        opening = 1 - max(0, 1 - age / .85) ** 3
        x, y = c.winfo_width() / 2, c.winfo_height() / 2
        r = min(x, y) * .86
        shape = x, y, self.fraction, self.color, opening
        if r > 10 and shape != self.last_shape:
            self.last_shape = shape
            c.delete("all")
            box = x-r, y-r, x+r, y+r
            width = r * .065
            c.create_oval(*box, outline="#29354B", width=width)
            if self.color == self.ACCENT:
                c.create_oval(*box, outline="#39305C", width=width * 1.8)
            for i in range(60):
                a = math.pi * i / 30
                points = [(x + r*k*math.cos(a), y + r*k*math.sin(a))
                          for k in (1.07, 1.115 if i % 5 == 0 else 1.09)]
                c.create_line(*points, fill="#596984", width=2 if i % 5 == 0 else 1)
            sweep = 360 * self.fraction * opening
            if sweep:
                c.create_arc(*box, start=90, extent=-min(sweep, 359.99),
                             style="arc", outline=self.color, width=width)
                a = math.radians(sweep)
                u, v = x+r*math.sin(a), y-r*math.cos(a)
                d = width * .7
                c.create_oval(u-d, v-d, u+d, v+d, fill=self.TEXT, outline=self.color, width=2)
            self.progress.set((1 - self.fraction) * opening)
        if self.color == self.ACCENT:
            self.pad.itemconfigure("lights", fill=self.GREEN if int(age*2)%2 else self.TEXT)
        self.root.after(24 if opening < 1 else 250, self.animate)
