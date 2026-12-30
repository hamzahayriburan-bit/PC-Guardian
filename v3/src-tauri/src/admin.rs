use crate::*;
use net::Login;
pub struct Admin {
    login: Option<Login>,
    saved: Value,
    found: Value,
    snapshot: Value,
    events: Vec<String>,
    path: PathBuf,
    pub(crate) busy: bool,
    online: bool,
    connected: bool,
    resuming: bool,
    next: Instant,
    last: Instant,
    generation: u64,
    seen: [String; 2],
    note: String,
    gaming: bool,
    pending: Option<Value>,
    last_stamp: String,
}
impl Admin {
    pub fn new(env: &Env, auto: bool) -> Self {
        let path = env.dir.join("paired.json");
        let mut saved = read(&path);
        if !saved.is_object() {
            saved = json!({})
        }
        let login = if auto && env.startup {
            win::restore().and_then(|(code, password)| {
                let ip = saved[&code].as_str()?.to_owned();
                net::valid(&ip, &code).then_some(Login { ip, code, password })
            })
        } else {
            None
        };
        let resuming = login.is_some();
        let a = Self {
            login,
            saved,
            path,
            found: json!({}),
            snapshot: Value::Null,
            events: vec![],
            busy: false,
            online: false,
            connected: false,
            resuming,
            next: Instant::now(),
            last: Instant::now(),
            generation: 0,
            seen: Default::default(),
            note: String::new(),
            gaming: false,
            pending: None,
            last_stamp: String::new(),
        };
        if !resuming && !env.testing {
            a.scan(env)
        }
        a
    }
    fn scan(&self, env: &Env) {
        let tx = env.tx.clone();
        thread::spawn(move || {
            let _ = tx.send(Event::Found(net::find().unwrap_or(json!({}))));
        });
    }
    fn start(&mut self, env: &Env, d: Value) -> Result<()> {
        let mut login = self.login.clone().context("No device")?;
        let op = txt(&d, "op").to_string();
        let n = d["minutes"].as_u64().unwrap_or_default() as u32;
        let msg = txt(&d, "reply").to_string();
        let id = self.generation;
        let tx = env.tx.clone();
        let retry = !self.online && self.saved[&login.code].is_string();
        self.busy = true;
        thread::spawn(move || {
            let mut result = login.request(&op, n, &msg, net::PORT);
            if retry && op == "status" && result.is_err() {
                if let Ok(map) = net::find() {
                    if let Some(ip) = map[&login.code].as_str() {
                        if ip != login.ip {
                            login.ip = ip.into();
                            result = login.request(&op, n, &msg, net::PORT);
                        }
                    }
                }
            }
            let _ = tx.send(Event::Response(id, login.ip, op, result));
        });
        Ok(())
    }
    fn log(&mut self, env: &Env, line: String) {
        self.events.insert(0, format!("{}   {}", stamp(), line));
        self.events.truncate(100);
        if let Some(l) = &self.login {
            let _ = write(
                &env.dir.join(format!("events-{}.json", l.code)),
                &serde_json::to_vec(&self.events).unwrap(),
            );
        }
    }
    fn lost(&mut self, env: &Env) {
        self.pending = None;
        if self.online {
            self.online = false;
            env.prune(|v| v["type"] != "request");
            let msg = format!(
                "{} · {} · {} / {}",
                env.t("Bağlantı kesildi · Son yanıt|Disconnected · Last response"),
                self.last_stamp,
                clock(seconds(&self.snapshot)),
                clock(seconds(&self.snapshot["game"]))
            );
            self.log(env, msg.clone());
            env.notice(json!({"type":"lost","text":msg}));
        }
    }
    pub fn tick(&mut self, env: &Env) -> Result<()> {
        if self.online && self.last.elapsed().as_secs() >= 5 {
            self.lost(env)
        }
        if !self.busy && self.login.is_some() && Instant::now() >= self.next {
            self.start(env, json!({"op":"status"}))?
        }
        Ok(())
    }
    pub fn found(&mut self, v: Value) {
        self.found = v;
        self.note.clear()
    }
    pub fn response(
        &mut self,
        env: &mut Env,
        id: u64,
        ip: String,
        op: String,
        res: Result<Value>,
    ) -> Result<()> {
        if self.generation != id {
            return Ok(());
        }
        self.busy = false;
        self.next = Instant::now() + Duration::from_secs(2);
        let v = match res {
            Ok(v) => v,
            Err(err) => {
                self.lost(env);
                self.note = format!("{}: {err}", env.t("Bağlantı hatası|Connection error"));
                if !self.connected && !self.resuming {
                    self.login = None
                }
                if self.resuming {
                    self.next = Instant::now() + Duration::from_secs(10)
                }
                return Ok(());
            }
        };
        let login = self.login.as_mut().context("Missing session")?;
        login.ip = ip.clone();
        let key = login.code.clone();
        if !self.connected {
            self.events = serde_json::from_value(read(&env.dir.join(format!("events-{key}.json"))))
                .unwrap_or_default();
            if self.resuming {
                env.hide();
                self.resuming = false
            }
        } else if !self.online {
            self.log(env, env.t("Bağlantı geri geldi|Reconnected").into());
        }
        if self.saved[&key] != ip {
            self.saved[&key] = json!(ip);
            write(&self.path, &serde_json::to_vec(&self.saved)?)?;
        }
        if self.online && v["plus"].is_object() {
            let flags = &v["plus"]["rules"]["alerts"];
            let old = txt(&self.snapshot["plus"], "game").to_owned();
            let new = txt(&v["plus"], "game");
            let mut messages = vec![];
            if old != new {
                if !old.is_empty() && flags[1] == true {
                    messages.push(format!("{} · {}", old, env.t("Oyun kapandı|Game ended")));
                }
                if !new.is_empty() && flags[0] == true {
                    messages.push(format!("{} · {}", new, env.t("Oyun açıldı|Game started")));
                }
            }
            if flags[2] == true {
                let (prev, current) = if new.is_empty() {
                    (&self.snapshot, &v)
                } else {
                    (&self.snapshot["game"], &v["game"])
                };
                if [900, 300]
                    .iter()
                    .any(|&n| seconds(prev) > n && seconds(current) <= n)
                {
                    messages.push(format!(
                        "{} · {}",
                        env.t("Kalan süre|Time left"),
                        clock(seconds(current))
                    ));
                }
            }
            for message in messages {
                self.log(env, message.clone());
                env.notice(json!({"type":"activity","text":message,"gaming":!new.is_empty()||!old.is_empty()}));
            }
        }
        let clock = &v["plus"]["clockEvent"];
        if clock.is_string()
            && clock != &self.snapshot["plus"]["clockEvent"]
            && v["plus"]["rules"]["clock"] == true
        {
            let message = format!(
                "{} · {}",
                env.t("Bilgisayar saati değişti|Computer clock changed"),
                clock.as_str().unwrap()
            );
            self.log(env, message.clone());
            env.notice(json!({"type":"activity","text":message}));
        }
        self.snapshot = v;
        self.online = true;
        self.connected = true;
        self.last = Instant::now();
        self.last_stamp = stamp();
        self.note = env
            .t(if self.snapshot["stale"] == true {
                "Talep değişti|Request changed"
            } else if self.snapshot["day_changed"] == true {
                "Gün değişti|Day changed"
            } else if op == "status" {
                "Her 2 saniyede güncellenir.|Refreshes every 2 seconds."
            } else {
                "İşlem tamamlandı|Changes saved"
            })
            .into();
        env.prune(|v| {
            v["type"] != "request"
                || v["ident"] == self.snapshot["request_id"]
                || v["ident"] == self.snapshot["game"]["request_id"]
        });
        for i in 0..2 {
            let b = if i == 0 {
                &self.snapshot
            } else {
                &self.snapshot["game"]
            };
            let ident = txt(b, "request_id");
            if !ident.is_empty() && self.seen[i] != ident {
                env.notice(request(b, i == 1))
            }
            self.seen[i] = ident.to_owned();
        }
        if let Some(d) = self.pending.take() {
            self.start(env, d)?
        }
        Ok(())
    }
    pub fn action(&mut self, env: &mut Env, d: &Value) -> Result<()> {
        let op = txt(d, "action");
        if op == "exit" || op == "restart" {
            return env.exit(op == "restart");
        }
        if op == "logout" || (!self.connected && op == "connect" && self.resuming) {
            if self.connected && env.startup {
                if !win::confirm(env.t("Otomatik giriş ve kayıtlı şifre kaldırılsın mı?|Remove automatic login and saved password?")){return Ok(())}
                env.toggle("", "")?;
            }
            let gen = self.generation + 1;
            *self = Self::new(env, false);
            self.generation = gen;
            env.dismiss();
            return Ok(());
        }
        if !self.connected {
            match op {
                "scan" => {
                    self.note = env.t("Cihaz aranıyor…|Searching…").into();
                    self.scan(env)
                }
                "forget" => {
                    let c = txt(d, "code");
                    if self.saved[c].is_string() {
                        if win::restore().is_some_and(|(code, _)| code == c) && env.startup {
                            env.toggle("", "")?
                        }
                        self.saved.as_object_mut().unwrap().remove(c);
                        write(&self.path, &serde_json::to_vec(&self.saved)?)?;
                        self.note = env.t("Eşleştirme kaldırıldı|Pairing removed").into();
                    }
                }
                "connect" if !self.busy => {
                    let ip = txt(d, "ip").trim().to_string();
                    let code = txt(d, "code").trim().to_lowercase();
                    ensure!(net::valid(&ip, &code), "IP / code");
                    if !self.saved[&code].is_string()&&!win::confirm(&format!("{ip}\n{code}\n{}",env.t("Diğer bilgisayardaki kodla aynı mı?|Does the code match the other computer?"))){return Ok(())}
                    self.login = Some(Login {
                        ip,
                        code,
                        password: txt(d, "password").into(),
                    });
                    self.note = env.t("Bağlanıyor…|Connecting…").into();
                    self.start(env, json!({"op":"status"}))?
                }
                _ => {}
            }
            return Ok(());
        }
        if op == "category" {
            self.gaming = d["category"] == "gaming";
            return Ok(());
        }
        if op == "startup" {
            let l = self.login.as_ref().unwrap();
            if env.startup||win::confirm(env.t("Windows ile başlasın mı? Şifre Windows Kimlik Bilgisi Yöneticisi’ne kaydedilecek. Bu oturumu kullananlar panele erişebilir.|Start with Windows and save the password in Credential Manager? Anyone using this session can access the panel.")){env.toggle(&l.code,&l.password)?;}
            return Ok(());
        }
        ensure!(self.online, "Offline");
        let mut gaming = d["category"] == "gaming";
        let mut n = d["minutes"].as_u64().unwrap_or(0);
        let mut suffix = String::new();
        match op {
            "reply" | "approve" | "reject" => {
                let ident = txt(d, "ident");
                ensure!(
                    !ident.is_empty() && self.seen.iter().any(|x| x == ident),
                    "Request changed"
                );
                gaming = self.seen[1] == ident;
                let b = if gaming {
                    &self.snapshot["game"]
                } else {
                    &self.snapshot
                };
                if op == "reply" {
                    env.prune(|v| v["type"] != "request" || v["ident"] != ident);
                    env.notice(request(b, gaming));
                    return Ok(());
                }
                n = b["requested"].as_u64().unwrap_or(0);
                suffix = format!(":{ident}");
            }
            "rules" | "restore" => {
                ensure!(self.snapshot["plus"].is_object());
                gaming = false;
                n = 1;
            }
            "refill" | "exhaust" => {
                ensure!(
                    self.snapshot["plus"]["canReset"] == true && d["day"] == self.snapshot["day"],
                    "Refresh device"
                );
                suffix = format!(":{}", txt(d, "day"));
                n = 1;
            }
            "subtract" | "limit" | "add" => {
                ensure!(d["day"] == self.snapshot["day"], "Day changed");
                if op == "subtract" {
                    suffix = format!(":{}", txt(d, "day"))
                }
            }
            _ => return Ok(()),
        }
        ensure!((1..=1440).contains(&n));
        let cmd = format!("{}{op}{suffix}", if gaming { "game_" } else { "" });
        let task = json!({"op":cmd,"minutes":n,"reply":txt(d,"reply")});
        if self.busy {
            ensure!(self.pending.is_none(), "Busy");
            self.pending = Some(task)
        } else {
            self.start(env, task)?
        }
        Ok(())
    }
    pub fn view(&self, env: &Env) -> Value {
        if !self.connected {
            let mut options = json!({});
            for map in [&self.found, &self.saved] {
                for (c, v) in map.as_object().into_iter().flatten() {
                    let ip = v.as_str().unwrap_or("");
                    if net::valid(ip, c) {
                        let label = if self.saved[c].is_string() {
                            env.t("Kayıtlı|Saved")
                        } else {
                            env.t("Yeni|New")
                        };
                        options[format!("{label} · {ip} · {}", &c[..8])] = json!([ip, c]);
                    }
                }
            }
            return json!({"login":true,"options":options,"note":self.note,"resuming":self.resuming,"connect":env.t(if self.resuming{"Otomatik bağlantıyı durdur|Stop reconnecting"}else{"Bağlan|Connect"})});
        }
        let mut b = self.snapshot.clone();
        let g = b["game"].take();
        let days = b["history"].take();
        let other = if self.gaming { &b } else { &g };
        let mut line = if self.online {
            format!(
                "{} · {} {}",
                env.t("Bağlı|Connected"),
                env.t(if self.gaming {
                    "Normal|Everyday"
                } else {
                    "Oyun|Gaming"
                }),
                clock(seconds(other))
            )
        } else {
            env.t("Çevrimdışı|Offline").into()
        };
        if self.online && other["requested"].as_u64().unwrap_or(0) > 0 {
            line.push_str(env.t(" · Talep var| · Request pending"))
        }
        if self.online && g["grace"].as_u64().unwrap_or(0) > 0 {
            line += &format!(
                " · {} {}",
                env.t("Kaydetme|Save"),
                clock(g["grace"].as_u64().unwrap())
            )
        }
        json!({"login":false,"lastSeen":self.last_stamp,"address":self.login.as_ref().map(|l|&l.ip),"note":self.note,"day":b["day"],"days":days,"events":self.events,"online":self.online,"connection":line,"busy":self.pending.is_some(),"budgets":{"everyday":b,"gaming":g}})
    }
}
fn stamp() -> String {
    chrono::Local::now().format("%d.%m.%Y %H:%M:%S").to_string()
}
fn seconds(b: &Value) -> u64 {
    b["remaining"].as_u64().unwrap_or(0)
}
fn request(b: &Value, gaming: bool) -> Value {
    json!({"type":"request","gaming":gaming,"ident":b["request_id"],"minutes":b["requested"],"reason":b["reason"]})
}
