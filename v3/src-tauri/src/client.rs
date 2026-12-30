use crate::*;
#[derive(Default)]
pub(crate) struct Reminders {
    active: f64,
    idle: f64,
    baseline: Option<f64>,
}
impl Reminders {
    pub fn sample(
        &mut self,
        enabled: bool,
        active: bool,
        dt: f64,
        wall: f64,
        uptime: f64,
    ) -> (bool, bool) {
        let offset = wall - uptime;
        let changed = self.baseline.is_some_and(|b| (offset - b).abs() >= 120.);
        if changed || self.baseline.is_none() {
            self.baseline = Some(offset);
        }
        if !enabled || dt >= 300. {
            self.active = 0.;
            self.idle = 0.;
        } else if active {
            self.idle = 0.;
            if dt <= 5. {
                self.active += dt;
            }
        } else {
            self.idle += dt;
            if self.idle >= 300. {
                self.active = 0.;
            }
        }
        let due = self.active >= 3600.;
        if due {
            self.active = 0.;
        }
        (due, changed)
    }
}
pub struct Client {
    reminders: Reminders,
    last_push: Option<Instant>,
    pub book: budget::Book,
    auth: Value,
    detector: win::Detector,
    input: win::Input,
    tick: Instant,
    save: Instant,
    game: Option<String>,
    start: Instant,
    locked: bool,
    expired: bool,
    warnings: [u32; 2],
    active: bool,
    listen: bool,
    dirty: [bool; 2],
}
impl Client {
    pub fn new(dir: PathBuf) -> Result<Self> {
        let auth = read(&dir.join("remote.json"));
        let book = budget::Book::load(dir)?;
        Ok(Self {
            reminders: Default::default(),
            last_push: None,
            expired: book.b[0].left() == 0,
            book,
            auth,
            detector: win::Detector::new(),
            input: win::Input::new(),
            tick: Instant::now(),
            save: Instant::now(),
            game: None,
            start: Instant::now(),
            locked: false,
            warnings: [0; 2],
            active: false,
            listen: false,
            dirty: [false; 2],
        })
    }
    pub fn listen(&mut self, tx: Sender<Event>) -> Result<()> {
        if self.listen || self.auth.is_null() {
            return Ok(());
        }
        net::serve(&self.book.dir, self.auth.clone(), net::PORT, move |d| {
            let (s, r) = mpsc::sync_channel(1);
            tx.send(Event::Lan(d, s, Instant::now()))
                .map_err(|_| anyhow!("closed"))?;
            Ok(r.recv_timeout(Duration::from_secs(3))?)
        })?;
        self.listen = true;
        Ok(())
    }
    pub fn flush(&mut self) -> Result<()> {
        for i in 0..2 {
            if self.dirty[i] {
                self.book.save(i)?;
                self.dirty[i] = false;
            }
        }
        self.save = Instant::now();
        Ok(())
    }
    pub fn tick(&mut self, env: &Env) -> Result<()> {
        let previous = self.game.clone();
        let g = self.detector.detect(&self.book.rules.games);
        self.book.source = self.detector.source.into();
        self.book.game = g.clone();
        if self.game != g {
            if let Some(name) = &g {
                if self.book.rules.phone
                    && self
                        .last_push
                        .is_none_or(|last| last.elapsed().as_secs() >= 5)
                {
                    push::activity(env, env.t("Oyun açıldı|Game started"), name.clone());
                    self.last_push = Some(Instant::now());
                }
            }
            self.start = Instant::now();
            self.game = g;
        }
        self.locked = win::locked();
        self.active = self.input.active() && !self.locked;
        let dt = self.tick.elapsed().as_secs_f64();
        self.tick = Instant::now();
        let local = chrono::Local::now();
        let wall = budget::now() + local.offset().local_minus_utc() as f64;
        let uptime = unsafe { windows_sys::Win32::System::SystemInformation::GetTickCount64() }
            as f64
            / 1000.;
        let (due, jump) =
            self.reminders
                .sample(self.book.rules.breaks, self.active, dt, wall, uptime);
        if due {
            env.notice(json!({"type":"break","text":env.t("60 dakika aktif kullanım. 5 dakika mola vermeyi hatırla.|60 minutes of activity. Consider taking a five-minute break.")}));
        }
        if jump && self.book.rules.clock {
            let stamp = local.format("%Y-%m-%d %H:%M:%S").to_string();
            self.book.clock_event = Some(stamp.clone());
            push::activity(
                env,
                env.t("Bilgisayar saati değişti|Computer clock changed"),
                stamp,
            );
        }
        if self.book.roll()? {
            self.warnings = [0; 2];
            self.expired = false
        }
        let mode = usize::from(self.game.is_some());
        for (i, b) in self.book.b.iter_mut().enumerate() {
            let before = b.used_seconds;
            b.tick(dt, self.active && i == mode);
            if i == 1 && b.used_seconds > before {
                if let Some(name) = &previous {
                    let map = b.played.entry(b.date.clone()).or_default();
                    let key: String = name.chars().take(48).collect();
                    let key = if map.len() >= 63 && !map.contains_key(&key) {
                        "…".into()
                    } else {
                        key
                    };
                    *map.entry(key).or_default() += b.used_seconds - before;
                }
            }
            self.dirty[i] |= b.used_seconds != before;
            let left = b.left();
            let threshold = if left == 0 {
                0
            } else if left <= 300 {
                5
            } else if left <= 900 {
                15
            } else {
                0
            };
            if threshold == 0 {
                self.warnings[i] = 0
            }
            if threshold > 0 && threshold != self.warnings[i] && mode == i && !self.locked {
                self.warnings[i] = threshold;
                env.notice(json!({"type":"warning","gaming":i==1,"clock":clock(left)}));
            }
        }
        let b = &mut self.book.b[1];
        let over = b.left() == 0;
        if !over || mode == 0 {
            env.prune(|v| v["type"] != "grace")
        }
        if over && mode == 1 && b.deadline == 0. {
            b.deadline = budget::now() + 300.;
            self.dirty[1] = true;
            env.notice(json!({"type":"grace","gaming":true,"deadline":b.deadline}));
        }
        if !env.testing {
            self.detector
                .close_supported(over && b.grace() == 0 && mode == 1 && !self.locked);
        }
        if self.book.b[0].left() > 0 {
            self.expired = false
        } else if !self.expired && mode == 0 && !self.locked {
            self.flush()?;
            self.expired = true;
            if !env.testing {
                win::lock()
            }
        }
        if self.save.elapsed().as_secs() >= 2 || !self.active || over {
            self.flush()?
        }
        Ok(())
    }
    pub fn view(&self, env: &Env) -> Value {
        let b = &self.book.b[0];
        let g = &self.book.b[1];
        let gaming = self.game.is_some();
        let (badge, status, mode) = if gaming && g.left() == 0 {
            (
                "Süre doldu|Time is up",
                "Kaydetme süresi|Save time",
                "gaming",
            )
        } else if !gaming && b.left() == 0 {
            (
                "Süre doldu|Time is up",
                "Günlük kullanım süresi tamamlandı|Daily allowance used up",
                "idle",
            )
        } else if self.locked {
            (
                "Kilitli|Locked",
                "Windows kilitli · Sayaç duraklatıldı|Windows locked · Timer paused",
                "idle",
            )
        } else if !self.active {
            (
                "Boşta|Idle",
                "Boşta · Sayaçlar duraklatıldı|Idle · Timers paused",
                "idle",
            )
        } else if gaming {
            (
                "Oyun modu|Gaming",
                "Oyun modu  ·  Normal süre duraklatıldı|Gaming  ·  Everyday timer paused",
                "gaming",
            )
        } else {
            (
                "Takip aktif|Tracking",
                "Aktif · Süre sayılıyor|Active · Counting down",
                "everyday",
            )
        };
        let mut status = env.t(status).to_owned();
        if gaming && g.left() == 0 {
            status = if g.grace() > 0 {
                format!("{} {}", status, clock(g.grace()))
            } else {
                env.t("Süre doldu · Oyunu kapat|Time is up · Close the game")
                    .into()
            }
        }
        if g.sleeping {
            status = format!("{} · {}", env.t("Uyku saati|Bedtime"), status);
        }
        json!({"diagnosis":{"source":self.book.source,"reset":b.reset_at,"night":g.sleeping,"day":b.date},"game":self.game,"status":status,"badge":env.t(badge),"used":clock(b.used_seconds as u64),
 "remote":self.listen,"remoteLabel":env.t(if self.listen{"Yerel yönetim açık|Remote access on"}else{"Uzaktan yönetim|Remote control"}),
 "ask":env.t(if b.requested+g.requested>0{"Talebi düzenle|Edit request"}else{"Ek süre iste|Request time"}),
 "requests":{"everyday":[b.requested,b.reason],"gaming":[g.requested,g.reason]},
 "timers":{"everydayTotal":b.total(),"everydayLeft":b.left(),"gamingTotal":g.total(),"gamingLeft":g.left(),"gamingElapsed":if gaming{self.start.elapsed().as_secs()}else{0},"mode":mode}})
    }
    pub fn action(&mut self, env: &mut Env, d: &Value) -> Result<()> {
        let op = txt(d, "action");
        if op == "ask" {
            ensure!(self.listen);
            self.book.ask(
                usize::from(d["category"] == "gaming"),
                u32::try_from(d["minutes"].as_u64().context("minutes")?)?,
                txt(d, "reason"),
            )?;
            let game = d["category"] == "gaming";
            let b = &self.book.b[game as usize];
            push::notify(
                env,
                b.request_id.clone().unwrap_or_default(),
                game,
                b.requested,
                None,
            );
            env.post(json!({"toast":env.t("Talep güncellendi|Request updated"),"close":true}));
            return Ok(());
        }
        // Env::exit(true) requires a newer signed update and spawns it before exiting.
        if op == "restart" {
            self.flush()?;
            return env.exit(true);
        }
        if !matches!(op, "exit" | "startup" | "remote" | "requestSetup") {
            return Ok(());
        }
        let setup = matches!(op, "remote" | "requestSetup") && self.auth.is_null();
        if !d["confirmed"].as_bool().unwrap_or(false) {
            env.show();
            env.post(json!({"auth":op,"create":setup,"required":!self.auth.is_null()}));
            return Ok(());
        }
        let pw = txt(d, "password");
        if setup {
            self.auth = net::setup(&self.book.dir, pw)?
        } else if !self.auth.is_null() {
            ensure!(
                net::authorize(&self.auth, pw),
                "Şifre yanlış / Incorrect password"
            )
        }
        match op {
            "exit" => {
                self.flush()?;
                env.exit(false)?
            }
            "startup" => env.toggle("", "")?,
            _ => {
                self.listen(env.tx.clone())?;
                env.post(json!({"pairing":self.auth["code"],"ips":net::ips()}))
            }
        }
        Ok(())
    }
}
