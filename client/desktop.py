"""Offline Stitch interface embedded in the existing Tk event loop."""
import ctypes
import json
import logging
import os
from pathlib import Path
import queue
import sys
import time
import tkinter as tk

from language import EN, tr

BASE = Path(__file__).resolve().parent


def attach(app, admin=False):
    try:
        app.desktop = Desktop(app, admin)
    except Exception:
        logging.exception("WebView2 unavailable. Using native controls.")


def text(widget):
    return widget.cget("text")


class Desktop:
    def __init__(self, app, admin):
        import clr
        lib = (BASE if getattr(sys, "frozen", False) else Path(sys.prefix)/"Lib/site-packages")/"webview/lib"
        native = lib/"runtimes/win-x64/native"
        self.loader = ctypes.WinDLL(str(native/"WebView2Loader.dll"))
        clr.AddReference("System.Windows.Forms")
        for assembly in ("Core", "WinForms"):
            clr.AddReference(str(lib/f"Microsoft.Web.WebView2.{assembly}.dll"))
        from Microsoft.Web.WebView2.WinForms import WebView2, CoreWebView2CreationProperties
        self.app, self.admin, self.root = app, admin, app.root
        self.host = tk.Frame(self.root, bg="#080f1d")
        self.path = (BASE/"stitch"/("admin.html" if admin else "client.html")).as_uri()
        self.view = v = WebView2()
        props = CoreWebView2CreationProperties()
        props.UserDataFolder = str(Path(os.environ["LOCALAPPDATA"])/"PCGuardian"/"WebView")
        v.CreationProperties = props
        v.AllowExternalDrop = False
        self.events = queue.SimpleQueue()
        self.ready = self.visible = self.closed = False
        self.gaming = False
        self.previous = None
        self.hidden = self.quiet = None
        self.next_snapshot = 0
        v.CoreWebView2InitializationCompleted += self.initialized
        handle = v.Handle.ToInt32()
        ctypes.windll.user32.SetParent(handle, self.host.winfo_id())
        self.host.bind("<Configure>", self.resize)
        self.host.bind("<Destroy>", self.dispose)
        v.EnsureCoreWebView2Async(None)
        self.root.after(50, self.poll)

    def dispose(self, event=None):
        if not self.closed:
            self.closed = True
            self.view.Dispose()

    def resize(self, e):
        if not self.closed:
            self.view.SetBounds(0, 0, e.width, e.height)

    def initialized(self, sender, event):
        try:
            if not event.IsSuccess:
                raise RuntimeError(event.InitializationException)
            self.core = core = self.view.CoreWebView2
            core.Settings.AreDevToolsEnabled = False
            core.Settings.AreDefaultContextMenusEnabled = False
            core.Settings.AreBrowserAcceleratorKeysEnabled = False
            core.Settings.IsPasswordAutosaveEnabled = False
            core.Settings.IsGeneralAutofillEnabled = False
            core.Settings.IsStatusBarEnabled = False
            core.NavigationStarting += self.navigation
            core.NewWindowRequested += self.block
            core.WebMessageReceived += self.message
            core.Navigate(self.path)
        except Exception:
            logging.exception("WebView initialization")

    def navigation(self, sender, e):
        e.Cancel = e.Uri != self.path

    def block(self, sender, e):
        e.Handled = True

    def message(self, sender, e):
        if e.Source == self.path:
            self.events.put(json.loads(e.WebMessageAsJson))

    def poll(self):
        if self.closed:
            return
        try:
            while not self.events.empty():
                self.handle(self.events.get())
                if self.closed:
                    return
            hidden = self.visible and self.root.state() in ("withdrawn", "iconic")
            if self.ready:
                quiet = hidden or (not self.admin and (bool(self.app.game) or self.app.wait_unlock))
                if quiet != self.quiet:
                    self.core.PostWebMessageAsJson(json.dumps(dict(quiet=quiet)))
                    self.quiet = quiet
                if hidden != self.hidden:
                    self.view.Visible = not hidden
                    self.hidden = hidden
                    self.next_snapshot = 0
            if self.ready and not hidden and time.monotonic() >= self.next_snapshot:
                self.next_snapshot = time.monotonic() + (0.28 if self.admin else 0.45)
                payload = json.dumps(self.snapshot())
                if payload != self.previous:
                    self.core.PostWebMessageAsJson(payload)
                    self.previous = payload
        except Exception:
            logging.exception("Desktop event")
            if self.closed:
                return
        self.root.after(400 if self.hidden else 100, self.poll)

    def snapshot(self):
        a = self.app
        ui = a if self.admin else a.ui
        data = dict(lang="en" if EN else "tr", update=text(ui.update_button))
        if self.admin:
            data.update(login=not a.credentials, note=text(a.note))
            if not a.credentials:
                self.gaming = False
                return dict(data, options=a.options, connect=text(a.connect_button), resuming=a.resuming)
            snap = a.snapshot or {}
            def budget(item):
                return {k:item.get(k,0) for k in ("base","remaining","bonus","deducted","used","requested","request_id")}
            game = snap.get("game",{})
            gaming = getattr(self, "gaming", False)
            other = snap if gaming else game
            summary = text(a.connection)
            if snap and other:
                from panel import clock
                label = tr("Normal","Everyday") if gaming else tr("Oyun","Gaming")
                summary = tr("Bağlı   ·   ","Connected   ·   ")+label+"  "+clock(other["remaining"])
                if other.get("requested"):
                    summary += tr(" · Talep var"," · Pending request")
                if game.get("grace"):
                    summary += tr(" · Kaydetme "," · Save ")+clock(game["grace"])
            return dict(data, budgets=dict(everyday=budget(snap),gaming=budget(game)),
                        online=bool(snap), day=snap.get("day",""), busy=bool(a.pending or a.busy not in (False,"status")),
                        startup=bool(a.auto.get()), connection=summary,
                        days=a.monitor.days if a.monitor else [], events=a.monitor.events if a.monitor else [])
        color = a.display_color
        timers = dict(everydayTotal=a.tracker.daily_limit, everydayLeft=a.tracker.get_remaining(),
                      gamingTotal=a.games.daily_limit, gamingLeft=a.games.get_remaining(),
                      gamingElapsed=int(time.monotonic()-a.game_start) if a.game else 0,
                      mode="gaming" if color==ui.ACCENT else "everyday" if color==ui.GREEN else "idle")
        return dict(data, timers=timers, status=a.display_status, used=a.format_time(a.tracker.get_used()),
                    badge=ui.badge_text(color), game=a.game, startup=bool(ui.startup.get()),
                    remote=bool(a.server), remoteLabel=text(ui.remote), ask=a.request_label,
                    requests=dict(everyday=[a.tracker.requested,a.tracker.reason],
                                  gaming=[a.games.requested,a.games.reason]))

    def handle(self, d):
        action = d["action"]
        a = self.app
        ui = a if self.admin else a.ui
        if action == "ready":
            self.ready = True
            self.previous = None
        elif action == "painted" and not self.visible:
            self.visible = True
            ui.covered = True
            width = min(1120, self.root.winfo_screenwidth()-60)
            height = min(830, self.root.winfo_screenheight()-100)
            self.root.geometry(f"{width}x{height}")
            self.root.minsize(810,610)
            self.host.place(x=0,y=0,relwidth=1,relheight=1)
            self.host.lift()
            self.root.after(250, self.host.lift)
        elif action == "error":
            logging.error("Stitch error %s %s",d.get("line"),d.get("message"))
            self.host.place_forget()
            ui.covered = False
            self.ready = False
            self.visible = False
        elif action in ("language","updates"):
            (ui.language_button if action=="language" else ui.update_button).invoke()
        elif self.admin:
            if not a.credentials:
                if action in ("connect","forget"):
                    if a.resuming and action=="connect":
                        a.login()
                        return
                    for name in ("ip","code","password"):
                        entry = getattr(a,name)
                        entry.delete(0,"end")
                        entry.insert(0,d.get(name,""))
                    if action=="connect":
                        a.call("status")
                    else:
                        a.forget()
                elif action=="scan":
                    a.scan()
                return
            if action=="startup":
                a.toggle_auto()
            elif action=="logout":
                a.logout()
            elif action=="category":
                self.gaming = d["category"]=="gaming"
                a.mode.set(tr("Oyun","Gaming") if self.gaming else tr("Normal kullanım","Everyday use"))
                a.switch(None)
            elif action in ("add","subtract","limit") and a.snapshot:
                if a.pending or a.busy not in (False, "status"):
                    self.core.PostWebMessageAsJson(json.dumps(dict(toast=tr(
                        "İşlem sürüyor. Birazdan tekrar deneyin.", "Busy. Try again shortly."))))
                    return
                if d["day"] != a.snapshot.get("day",""):
                    self.core.PostWebMessageAsJson(json.dumps(dict(toast=tr(
                        "Gün değişti. Süreyi kontrol edin.", "Date changed. Check the balance."))))
                    return
                n = d["minutes"]
                if type(n) is int and 1<=n<=1440:
                    a.call(action,n,d["category"]=="gaming")
            elif action in ("reply","approve","reject") and a.snapshot:
                ident = d["ident"]
                if ident in a.requests.active:
                    if action=="reply":
                        a.requests.reopen(ident)
                    else:
                        a.requests.decide(ident,action)
                elif action=="approve" and not ident and a.requested:
                    a.answer(action)
        elif action=="startup":
            ui.startup.toggle()
        elif action=="remote":
            a.manage_connection()
        elif action=="exit":
            a.exit_requested()
        elif action=="requestSetup":
            a.ask_time()
        elif action=="ask" and a.server:
            try:
                target = a.games if d["category"]=="gaming" else a.tracker
                target.ask(d["minutes"],d["reason"])
                msg = tr("Talep güncellendi","Request updated")
                self.core.PostWebMessageAsJson(json.dumps(dict(toast=msg,close=True)))
            except (ValueError,OSError) as exc:
                self.core.PostWebMessageAsJson(json.dumps(dict(toast=str(exc))))
