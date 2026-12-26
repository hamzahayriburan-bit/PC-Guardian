import language
from language import EN, tr
import math
import updates
import time
import tkinter as tk

import customtkinter as ctk


BG = "#080F1D"
PANEL = "#111C30"
TEXT = "#F2F6FF"
MUTED = "#A4B5CD"
MINT = "#5EE7C3"
LILAC = "#B7A1FF"
EDGE = "#293951"


def label(parent, text, size=14, color=TEXT, bold=False, face="Segoe UI"):
    return ctk.CTkLabel(parent, text=text, text_color=color,
                        font=(face, size, "bold" if bold else "normal"))


def brand(parent, title):
    logo = tk.Canvas(parent, width=38, height=42, bg=BG, highlightthickness=0)
    logo.pack(side="left")
    logo.create_polygon(19,3,35,9,34,24,29,32,19,39,9,32,4,24,3,9,
                        outline=MINT, fill="#123334", width=2)
    logo.create_line(11,20,17,26,27,14,width=3,fill=MINT)
    label(parent, title, 23, bold=True).pack(side="left",padx=10)


def mix(first, last, t):
    return "#" + "".join(f"{round(int(first[i:i+2],16)*(1-t)+int(last[i:i+2],16)*t):02x}"
                          for i in (1,3,5))


class Dial:
    def __init__(self, parent, column, title, accent, bg):
        self.accent = accent
        self.bg = bg
        self.card = card = ctk.CTkFrame(parent, corner_radius=22, fg_color=bg,
                                        border_width=1, border_color=EDGE)
        card.grid(row=0, column=column, sticky="nsew", padx=(9,0) if column else (0,9))
        label(card,title,19,accent,True).place(relx=.065,rely=.09,anchor="w")
        self.percent = label(card,"",14,accent,True)
        self.percent.configure(fg_color=mix(bg,accent,.12),width=94,height=30,corner_radius=15)
        self.percent.place(relx=.93,rely=.09,anchor="e")
        self.canvas = tk.Canvas(card,bg=bg,highlightthickness=0)
        self.canvas.place(relx=.5,rely=.506,relwidth=.95,relheight=.74,anchor="center")
        label(card,tr("KALAN SÜRE", 'TIME LEFT'),12,MUTED,True).place(relx=.5,rely=.405,anchor="center")
        self.time = label(card,"--:--:--",46,TEXT,True,"Consolas")
        self.time.place(relx=.5,rely=.51,anchor="center")
        self.limit = label(card,"",14,accent)
        self.limit.place(relx=.5,rely=.605,anchor="center")
        self.caption = label(card,"",15,TEXT,True)
        self.caption.configure(fg_color=mix(bg,accent,.10),corner_radius=15,height=32,width=154)
        self.caption.place(relx=.5,rely=.845,anchor="center")
        self.note = label(card,"",13,MUTED)
        self.note.place(relx=.5,rely=.918,anchor="center")
        self.target = self.value = self.origin = 0
        self.since = time.monotonic()
        self.last = None
        self.active = False

    def set(self, fraction, active):
        fraction = max(0,min(1,fraction))
        if fraction != self.target:
            self.origin, self.target = self.value, fraction
            self.since = time.monotonic()
        if abs(self.target-self.origin)<.004:
            self.origin = self.value = self.target
        self.active = active
        self.caption.configure(text_color=self.accent if active else TEXT)
        self.card.configure(border_color=mix(EDGE,self.accent,.55) if active else EDGE)
        self.percent.configure(text=(f'{math.ceil(100 * fraction)}% left' if EN else f"%{math.ceil(100*fraction)} kaldı"))

    def draw(self, age):
        c = self.canvas
        x,y = c.winfo_width()/2,c.winfo_height()/2
        r = min(x,y)*.875
        if r < 20:
            return False
        t = min(1,max(0,age/.9 if age < 1 or self.last is None else (time.monotonic()-self.since)/.42))
        self.value = self.origin+(self.target-self.origin)*(1-(1-t)**3)
        shape = x,y,round(self.value,3),self.active
        if shape == self.last:
            return t < 1 and self.target != self.origin
        self.last = shape
        c.delete("all")
        def point(deg, scale=1):
            angle = math.radians(deg)
            return x+r*scale*math.cos(angle),y-r*scale*math.sin(angle)
        def dot(deg,d,color):
            u,v = point(deg)
            c.create_oval(u-d,v-d,u+d,v+d,fill=color,outline="")
        box = x-r,y-r,x+r,y+r
        track = mix(self.bg,self.accent,.14)
        width = max(6,r*.091)
        for i in (12,8,4):
            c.create_arc(*box,start=225,extent=-270*self.value,style="arc",
                         outline=mix(self.bg,self.accent,(16-i)/95),width=width+i)
        c.create_arc(*box,start=225,extent=-270,style="arc",outline=track,width=width)
        for a in (225,-45):
            dot(a,width/2,track)
        for i in range(91):
            a = 225-i*3
            col = mix(self.bg,self.accent,.62 if i%5==0 else .32) if i/90 <= self.value else "#39455B"
            c.create_line(*point(a,1.067),*point(a,1.13 if i%5==0 else 1.098),
                          fill=col,width=2 if i%5==0 else 1)
        end = 225-270*self.value
        if self.value:
            base = "#238D9A" if self.accent == MINT else "#6B58BD"
            dot(225,width/2,base)
            count = max(1,math.ceil(80*self.value))
            for i in range(count):
                a = 225-270*self.value*i/count
                c.create_arc(*box,start=a,extent=-270*self.value/count-.4,style="arc",
                             outline=mix(base,self.accent,(i+1)/count),width=width)
            dot(end,width*.85,self.accent)
            dot(end,width*.43,self.bg)
            dot(end,width*.25,TEXT)
        return t < 1 and self.target != self.origin


class GuardianInterface:
    BG, PANEL, TEXT, MUTED = BG, PANEL, TEXT, MUTED
    GREEN, ACCENT = MINT, LILAC
    ORANGE, RED = "#FFC270", "#FF8493"

    def __init__(self,root,config):
        self.root = root
        root.title("PC Guardian")
        root.geometry("960x660")
        root.minsize(800,590)
        root.configure(fg_color=BG)
        header = ctk.CTkFrame(root,fg_color="transparent")
        header.pack(fill="x",padx=30,pady=(22,18))
        brand(header,"PC Guardian")
        label(header,"v"+config["version"],12,MUTED).pack(side="left")
        self.badge = ctk.CTkLabel(header,text="",height=33,width=138,corner_radius=17,
                                  font=("Segoe UI",13,"bold"))
        self.exit = ctk.CTkButton(header,text=tr("Çıkış", 'Exit'),width=66,height=32,fg_color="#202C41")
        self.exit.pack(side="right",padx=(12,0))
        self.badge.pack(side="right")
        self.language_button = language.button(header)
        self.update_button = updates.button(header)
        body = ctk.CTkFrame(root,fg_color="transparent")
        body.pack(fill="both",expand=True,padx=30)
        body.grid_columnconfigure((0,1),weight=1,uniform="dial")
        body.grid_rowconfigure(0,weight=1)
        self.normal = Dial(body,0,tr("Normal kullanım", 'Everyday use'),MINT,PANEL)
        self.games = Dial(body,1,tr("Oyun", 'Gaming'),LILAC,"#1D1D36")
        self.canvas = self.normal.canvas
        self.timer_label, self.limit = self.normal.time,self.normal.limit
        self.used_label = self.normal.caption
        self.game_left,self.game_name,self.session = self.games.time,self.games.caption,self.games.note
        self.normal.note.configure(text=tr("Bugün kullanılan süre", 'Used today'))
        status = ctk.CTkFrame(root,fg_color="transparent")
        status.pack(fill="x",padx=34,pady=(10,4))
        self.status_label = label(status,"",14,TEXT,True)
        self.status_label.pack(side="left")
        label(status,tr("Her gece 00.00’da yenilenir", 'Resets at midnight'),13,MUTED).pack(side="right")
        footer = ctk.CTkFrame(root,fg_color="transparent")
        footer.pack(fill="x",padx=30,pady=(6,20))
        self.startup = ctk.CTkSwitch(footer,text=tr("Windows ile başlat", 'Start with Windows'),progress_color="#21796C")
        self.startup.pack(side="left")
        self.ask = ctk.CTkButton(footer,text=tr("Ek süre iste", 'Request time'),fg_color=MINT,text_color=BG,
                                 hover_color="#45C6A8",height=39,font=("Segoe UI",14,"bold"))
        self.ask.pack(side="right")
        self.remote = ctk.CTkButton(footer,text=tr("Uzaktan yönetim", 'Remote control'),fg_color="#25324A",height=39)
        self.remote.pack(side="right",padx=12)
        self.start = time.monotonic()
        root.after(20,self.animate)

    def refresh(self,used_fraction,color,game,elapsed,game_fraction=1):
        self.normal.set(1-used_fraction,color==MINT)
        self.games.set(game_fraction,color==LILAC)
        title = game or tr("Oyun açık değil", 'No game running')
        self.game_name.configure(text=title[:29]+"…" if len(title)>30 else title)
        self.session.configure(text=(f'Elapsed   {elapsed}' if EN else f"Geçen süre   {elapsed}") if game else tr("Oyun sayacı beklemede", 'Game timer on standby'))
        state = self.badge_text(color)
        self.badge.configure(text="●   "+state,text_color=color,fg_color=mix(BG,color,.13))

    def badge_text(self, color):
        return {MINT:tr("Takip aktif", 'Tracking'), self.ORANGE:tr("Boşta", 'Idle'), LILAC:tr("Oyun modu", 'Gaming'), self.RED:tr("Süre doldu", 'Time is up')}[color]

    def animate(self):
        age = time.monotonic()-self.start
        if getattr(self, "covered", False) or self.root.state() in ('withdrawn', 'iconic'):
            self.root.after(350, self.animate)
            return
        moving = self.normal.draw(age) | self.games.draw(age)
        for dial in (self.normal,self.games):
            if dial.active:
                pulse = .43+.22*math.sin(age*2.4)
                dial.card.configure(border_color=mix(EDGE,dial.accent,pulse))
        self.root.after(28 if moving else 160,self.animate)
