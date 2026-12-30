#![windows_subsystem = "windows"]
use anyhow::{anyhow, bail, ensure, Context, Result};
use serde_json::{json, Value};
use std::{
    fs,
    path::{Path, PathBuf},
    sync::{
        mpsc::{self, Sender, SyncSender},
        Arc,
    },
    thread,
    time::{Duration, Instant},
};
use tauri::{Manager, WebviewUrl, WebviewWindow, WebviewWindowBuilder};
mod admin;
mod budget;
mod client;
mod net;
mod push;
mod update;
mod win;

fn local() -> PathBuf {
    PathBuf::from(std::env::var_os("LOCALAPPDATA").unwrap())
}
fn read(p: &Path) -> Value {
    fs::read(p)
        .ok()
        .and_then(|v| serde_json::from_slice(&v).ok())
        .unwrap_or_default()
}
fn write(p: &Path, b: &[u8]) -> Result<()> {
    let temp = p.with_extension(format!("{}.tmp", std::process::id()));
    fs::write(&temp, b)?;
    fs::rename(temp, p)?;
    Ok(())
}
fn txt<'a>(d: &'a Value, k: &str) -> &'a str {
    d[k].as_str().unwrap_or("")
}
fn clock(s: u64) -> String {
    format!("{:02}:{:02}:{:02}", s / 3600, s / 60 % 60, s % 60)
}
enum Event {
    Ui(Value),
    Lan(Value, SyncSender<Value>, Instant),
    Found(Value),
    Response(u64, String, String, Result<Value>),
    Update(Result<Option<String>>, bool),
    PushFailed,
    Wake,
    Hide,
}
#[tauri::command]
fn dispatch(window: WebviewWindow, tx: tauri::State<'_, Sender<Event>>, data: Value) {
    if window.label() == "notice"
        && !matches!(
            txt(&data, "action"),
            "approve" | "reject" | "dismiss" | "noticeReady" | "openRequest" | "show"
        )
    {
        return;
    }
    let _ = tx.send(Event::Ui(data));
}
struct Env {
    win: WebviewWindow,
    tx: Sender<Event>,
    dir: PathBuf,
    admin: bool,
    english: bool,
    startup: bool,
    update: String,
    checking: bool,
    ready: bool,
    hidden: bool,
    notices: std::cell::RefCell<Vec<Value>>,
    last: Value,
    testing: bool,
}
impl Env {
    fn t<'a>(&self, s: &'a str) -> &'a str {
        let (a, b) = s.split_once('|').unwrap_or((s, s));
        if self.english {
            b
        } else {
            a
        }
    }
    fn post(&self, d: Value) {
        let _ = self.win.eval(format!("window.receive?.({d})"));
    }
    fn show(&mut self) {
        self.hidden = false;
        self.last = Value::Null;
        let _ = self.win.show();
        let _ = self.win.unminimize();
        let _ = self.win.set_focus();
        self.post(json!({"quiet":false}));
    }
    fn hide(&mut self) {
        self.hidden = true;
        self.post(json!({"quiet":true}));
        let _ = self.win.hide();
    }
    fn dismiss(&self) {
        self.notices.borrow_mut().clear();
        if let Some(w) = self.win.get_webview_window("notice") {
            let _ = w.destroy();
        }
    }
    fn notice(&self, v: Value) {
        if self.testing {
            return;
        }
        win::beep();
        let waiting = !self.notices.borrow().is_empty();
        self.notices.borrow_mut().push(v);
        if waiting {
            return;
        }
        if let Some(w) = self.win.get_webview_window("notice") {
            let _ = w.show();
            self.send_notice();
            return;
        }
        let mut builder = WebviewWindowBuilder::new(
            self.win.app_handle(),
            "notice",
            WebviewUrl::App("notice.html".into()),
        )
        .title("PC Guardian")
        .inner_size(430., 326.)
        .always_on_top(true)
        .focused(false)
        .resizable(false)
        .skip_taskbar(true);
        if let Ok(Some(m)) = self.win.primary_monitor() {
            let s = m.scale_factor();
            let area = m.work_area();
            builder = builder.position(
                ((area.position.x as f64 + area.size.width as f64) / s - 460.).max(0.),
                ((area.position.y as f64 + area.size.height as f64) / s - 390.).max(0.),
            );
        }
        if let Ok(w) = builder.build() {
            let tx = self.tx.clone();
            w.on_window_event(move |e| {
                if let tauri::WindowEvent::CloseRequested { api, .. } = e {
                    api.prevent_close();
                    let _ = tx.send(Event::Ui(json!({"action":"dismiss"})));
                }
            });
        }
    }
    fn send_notice(&self) {
        if let (Some(w), Some(v)) = (
            self.win.get_webview_window("notice"),
            self.notices.borrow().first(),
        ) {
            let _ = w.eval(format!("window.display?.({v},{})", self.english));
        }
    }
    fn prune(&self, keep: impl Fn(&Value) -> bool) {
        let removed = {
            let mut q = self.notices.borrow_mut();
            let changed = q.first().is_some_and(|v| !keep(v));
            q.retain(keep);
            changed
        };
        if removed {
            if self.notices.borrow().is_empty() {
                self.dismiss()
            } else {
                self.send_notice()
            }
        }
    }
    fn next_notice(&self) {
        if !self.notices.borrow().is_empty() {
            self.notices.borrow_mut().remove(0);
        }
        if self.notices.borrow().is_empty() {
            self.dismiss()
        } else {
            self.send_notice()
        }
    }
    fn toggle(&mut self, c: &str, p: &str) -> Result<()> {
        win::startup(self.admin, !self.startup, c, p)?;
        self.startup = win::enabled(self.admin);
        Ok(())
    }
    fn exit(&self, restart: bool) -> Result<()> {
        if restart {
            let v = update::ready().context("No pending update")?;
            let mut cmd = std::process::Command::new(
                update::install(self.admin)?
                    .parent()
                    .unwrap()
                    .parent()
                    .unwrap()
                    .join(v)
                    .join(update::exe(self.admin)),
            );
            cmd.arg("--after-update");
            if self.admin && self.startup {
                cmd.arg("--auto-panel");
            }
            cmd.spawn()?;
        }
        self.win.app_handle().exit(0);
        Ok(())
    }
    fn check(&mut self, manual: bool) {
        if self.checking || self.testing {
            return;
        }
        self.checking = true;
        self.update = self.t("Denetleniyor…|Checking…").into();
        let tx = self.tx.clone();
        thread::spawn(move || {
            let _ = tx.send(Event::Update(update::check(), manual));
        });
    }
    fn handle(
        &mut self,
        d: &Value,
        c: &mut Option<client::Client>,
        a: &mut Option<admin::Admin>,
    ) -> Result<()> {
        let op = txt(d, "action");
        if self.testing && op == "frames" {
            write(&self.dir.join("fps.json"), &serde_json::to_vec(d)?)?;
            return Ok(());
        }
        if self.testing && !matches!(op, "ready" | "painted" | "verified" | "error") {
            return Ok(());
        }
        match op {
            "ready" => {
                self.ready = true;
                self.last = Value::Null;
            }
            "painted" => {
                if self.testing && !std::env::args().any(|x| x == "--benchmark") {
                    self.win
                        .eval(include_str!("ui_test.js").replace("__VERSION__", update::VERSION))?;
                }
            }
            "verified" if self.testing => self.win.app_handle().exit(0),
            "error" => {
                if self.testing {
                    self.win.app_handle().exit(2)
                } else {
                    self.post(json!({"toast":txt(d,"message")}))
                }
            }
            "noticeReady" => self.send_notice(),
            "dismiss" => self.next_notice(),
            "show" | "openRequest" => {
                self.next_notice();
                self.show();
                if op == "openRequest" {
                    self.post(json!({"requestGame":true}));
                }
            }
            "language" => {
                self.english = !self.english;
                write(
                    &self.dir.join("language.txt"),
                    if self.english { b"en" } else { b"tr" },
                )?;
            }
            "updates" => {
                self.post(json!({"settings":true,"version":update::VERSION,"automatic":update::auto().exists(),"pending":update::ready()}));
            }
            "auto" => {
                let path = update::auto();
                if d["on"] == true {
                    fs::create_dir_all(path.parent().unwrap())?;
                    write(&path, b"")?;
                    self.check(false)
                } else if path.exists() {
                    fs::remove_file(path)?;
                    self.update = self.t("Güncellemeler|Updates").into();
                }
            }
            "check" => self.check(true),
            _ => {
                if let Some(a) = a {
                    a.action(self, d)?;
                    if matches!(op, "approve" | "reject") {
                        self.prune(|v| v["type"] != "request" || v["ident"] != d["ident"]);
                    }
                }
                if let Some(c) = c {
                    c.action(self, d)?
                }
            }
        }
        Ok(())
    }
    fn run(mut self, rx: mpsc::Receiver<Event>, wake: usize, auto: bool) -> Result<()> {
        let mut client = if self.admin {
            None
        } else {
            Some(client::Client::new(self.dir.clone())?)
        };
        if let Some(c) = &mut client {
            if !self.testing {
                if let Err(e) = c.listen(self.tx.clone()) {
                    self.notice(json!({"type":"lost","text":e.to_string()}))
                }
            }
        }
        let mut admin = self.admin.then(|| admin::Admin::new(&self, auto));
        let mut tick = Instant::now();
        let mut minimized = false;
        let mut restart = None;
        let mut announce = !self.testing && update::first_launch(self.admin);
        let mut check = tick + Duration::from_secs(3);
        loop {
            let event = rx.recv_timeout(tick.saturating_duration_since(Instant::now()));
            let res = match event {
                Ok(Event::Ui(d)) => self.handle(&d, &mut client, &mut admin),
                Ok(Event::PushFailed) => {
                    self.post(json!({"toast":self.t("Telefon bildirimi gönderilemedi|Phone notification delivery failed")}));
                    Ok(())
                }
                Ok(Event::Wake) => {
                    self.show();
                    Ok(())
                }
                Ok(Event::Hide) => {
                    self.hide();
                    Ok(())
                }
                Ok(Event::Lan(d, tx, ts)) => {
                    if ts.elapsed().as_secs() < 2 {
                        if let Some(c) = &mut client {
                            let op = txt(&d, "action");
                            if matches!(op, "subscribe" | "unsubscribe") {
                                let _ = tx.send(
                                    push::register(&self.dir, &d)
                                        .unwrap_or_else(|_| json!({"error":"Sender unavailable"})),
                                );
                                continue;
                            }
                            let game = op.starts_with("game_");
                            let old = c.book.b[game as usize]
                                .request_id
                                .clone()
                                .unwrap_or_default();
                            match c.book.command(&d) {
                                Ok((v, notice)) => {
                                    let _ = tx.send(v);
                                    if let Some(n) = notice {
                                        push::notify(
                                            &self,
                                            old,
                                            game,
                                            n["minutes"].as_u64().unwrap_or(0) as u32,
                                            Some(n["accepted"] == true),
                                        );
                                        self.notice(n)
                                    }
                                }
                                Err(_) => {
                                    let _ = tx.send(json!({"error":"Invalid command"}));
                                }
                            }
                        }
                    }
                    Ok(())
                }
                Ok(Event::Found(v)) => {
                    if let Some(a) = &mut admin {
                        a.found(v)
                    }
                    Ok(())
                }
                Ok(Event::Response(id, ip, op, res)) => {
                    admin.as_mut().unwrap().response(&mut self, id, ip, op, res)
                }
                Ok(Event::Update(res, manual)) => {
                    if matches!(&res, Ok(Some(_))) {
                        restart = Some(manual);
                    }
                    self.checking = false;
                    self.update = match res {
                        Ok(Some(v)) => format!("v{v} {}", self.t("hazır|ready")),
                        Ok(None) => self.t("Güncel|Up to date").into(),
                        Err(_) => self.t("Kontrol başarısız|Check failed").into(),
                    };
                    Ok(())
                }
                Err(mpsc::RecvTimeoutError::Disconnected) => break,
                _ => Ok(()),
            };
            if let Err(e) = res {
                self.post(json!({"toast":e.to_string()}))
            }
            if let Some(manual) = restart {
                if !admin.as_ref().is_some_and(|a| a.busy) {
                    restart = None;
                    if manual || update::auto().exists() {
                        let result = client
                            .as_mut()
                            .map(|c| c.flush())
                            .transpose()
                            .and_then(|_| self.exit(true));
                        match result {
                            Ok(())=>break,
                            Err(e)=>self.post(json!({"toast":format!("{}: {e}",self.t("Yeniden başlatılamadı|Restart failed"))})),
                        }
                    }
                }
            }
            if Instant::now() >= tick {
                tick = Instant::now() + Duration::from_millis(500);
                if !self.testing || std::env::args().any(|x| x == "--benchmark") {
                    if wake != 0 && win::wake(wake) {
                        self.show()
                    }
                    if let Some(c) = &mut client {
                        c.tick(&self)?
                    }
                    if let Some(a) = &mut admin {
                        a.tick(&self)?
                    }
                    if Instant::now() >= check {
                        check = Instant::now() + Duration::from_secs(21600);
                        if update::auto().exists() {
                            self.check(false)
                        }
                    }
                }
            }
            let iconic = !self.hidden && self.win.is_minimized().unwrap_or(false);
            if self.ready && !self.hidden && minimized != iconic {
                self.post(json!({"quiet":iconic}));
                minimized = iconic;
            }
            if self.ready && !self.hidden && !iconic {
                let mut d = if let Some(c) = &client {
                    c.view(&self)
                } else {
                    admin.as_ref().unwrap().view(&self)
                };
                d["startup"] = json!(self.startup);
                d["lang"] = json!(self.t("tr|en"));
                d["update"] = json!(self.update);
                d["version"] = json!(update::VERSION);
                if self.last != d {
                    self.post(d.clone());
                    self.last = d;
                    if announce {
                        announce = false;
                        self.post(json!({"updated":true,"toast":format!("PC Guardian v{} {}",update::VERSION,self.t("güncellendi|updated"))}));
                        let _ = write(&update::seen(self.admin), update::VERSION.as_bytes());
                    }
                }
            }
        }
        Ok(())
    }
}
fn main() {
    if let Err(e) = run() {
        if !std::env::args().any(|x| x == "--self-test") {
            win::alert(&format!("{e:#}"))
        }
        std::process::exit(1)
    }
}
fn run() -> Result<()> {
    let _ = rustls::crypto::ring::default_provider().install_default();
    let args: Vec<_> = std::env::args().collect();
    let flag = |s: &str| args.iter().any(|a| a == s);
    let admin = flag("--admin")
        || std::env::current_exe()?
            .file_name()
            .unwrap()
            .eq_ignore_ascii_case("Yonetici.exe");
    let auto = admin && flag("--auto-panel");
    let testing = flag("--self-test");
    if !testing {
        if let Some(v) = update::ready() {
            update::launch(&v, admin, auto)?;
            return Ok(());
        }
    }
    let mut guard = None;
    if !testing {
        for _ in 0..if flag("--after-update") { 40 } else { 1 } {
            guard = win::instance(admin, auto || flag("--after-update"))?;
            if guard.is_some() {
                break;
            }
            thread::sleep(Duration::from_millis(100));
        }
        if guard.is_none() {
            return Ok(());
        }
    }
    let wake = guard.as_ref().map(|(_, event)| event.id()).unwrap_or(0);
    let dir = if testing {
        std::env::temp_dir().join(format!("pcg-test-{}", std::process::id()))
    } else {
        local().join("PCGuardian")
    };
    fs::create_dir_all(&dir)?;
    let english = fs::read_to_string(dir.join("language.txt")).is_ok_and(|v| v == "en");
    let (tx, rx) = mpsc::channel::<Event>();
    let bench = testing && flag("--benchmark");
    if testing {
        thread::spawn(move || {
            thread::sleep(Duration::from_secs(if bench { 120 } else { 20 }));
            std::process::exit(3)
        });
    }
    tauri::Builder::default()
        .manage(tx.clone())
        .invoke_handler(tauri::generate_handler![dispatch])
        .setup(move |app| {
            let title = if admin {
                if english {
                    "PC Guardian / Admin"
                } else {
                    "PC Guardian / Yönetici"
                }
            } else {
                "PC Guardian"
            };
            let page = if admin { "admin.html" } else { "client.html" };
            let mut builder = WebviewWindowBuilder::new(app, "main", WebviewUrl::App(page.into()))
                .title(title)
                .inner_size(1120., 830.)
                .min_inner_size(790., 580.)
                .center()
                .visible(!testing)
                .on_navigation(|url| url.host_str() == Some("tauri.localhost"));
            if let Some(m) = app.primary_monitor()? {
                let s = m.scale_factor();
                let area = m.work_area();
                builder = builder.inner_size(
                    (area.size.width as f64 / s - 45.).min(1120.),
                    (area.size.height as f64 / s - 55.).min(830.),
                );
            }
            if testing {
                builder = builder.data_directory(dir.join("webview"));
            }
            let win = builder.build()?;
            if bench {
                let w = win.clone();
                let t = tx.clone();
                thread::spawn(move || {
                    thread::sleep(Duration::from_secs(2));
                    let _ = w.eval("window.collectFrames=true");
                    let _ = w.show();
                    thread::sleep(Duration::from_secs(48));
                    let _ = w.eval("document.querySelector('#btn-snow').click()");
                    thread::sleep(Duration::from_secs(32));
                    let _ = t.send(Event::Hide);
                    thread::sleep(Duration::from_secs(24));
                    w.app_handle().exit(0);
                });
            }
            if !testing {
                use tauri::{
                    menu::{Menu, MenuItem},
                    tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
                };
                let open = MenuItem::with_id(
                    app,
                    "open",
                    if english { "Open" } else { "Aç" },
                    true,
                    None::<&str>,
                )?;
                let quit = MenuItem::with_id(
                    app,
                    "exit",
                    if english { "Exit" } else { "Tamamen kapat" },
                    true,
                    None::<&str>,
                )?;
                let menu = Menu::with_items(app, &[&open, &quit])?;
                let (t, u, v) = (tx.clone(), tx.clone(), tx.clone());
                TrayIconBuilder::new()
                    .icon(app.default_window_icon().unwrap().clone())
                    .tooltip(title)
                    .menu(&menu)
                    .show_menu_on_left_click(false)
                    .on_menu_event(move |_, ev| {
                        let _ = t.send(if ev.id().as_ref() == "exit" {
                            Event::Ui(json!({"action":"exit"}))
                        } else {
                            Event::Wake
                        });
                    })
                    .on_tray_icon_event(move |_, e| {
                        if matches!(
                            e,
                            TrayIconEvent::Click {
                                button: MouseButton::Left,
                                button_state: MouseButtonState::Up,
                                ..
                            }
                        ) {
                            let _ = u.send(Event::Wake);
                        }
                    })
                    .build(app)?;
                win.on_window_event(move |e| {
                    if let tauri::WindowEvent::CloseRequested { api, .. } = e {
                        api.prevent_close();
                        let _ = v.send(Event::Hide);
                    }
                });
            }
            let env = Env {
                win: win.clone(),
                tx,
                dir,
                admin,
                english,
                startup: win::enabled(admin),
                ready: false,
                hidden: false,
                notices: Default::default(),
                checking: false,
                update: if english { "Updates" } else { "Güncellemeler" }.into(),
                last: Value::Null,
                testing,
            };
            thread::spawn(move || {
                if let Err(e) = env.run(rx, wake, auto) {
                    if !testing {
                        win::alert(&format!("{e:#}"))
                    }
                    win.app_handle().exit(1)
                }
            });
            Ok(())
        })
        .run(tauri::generate_context!())?;
    Ok(())
}
#[cfg(test)]
mod tests;
