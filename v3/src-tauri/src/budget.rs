use crate::*;
use chrono::{Datelike, Timelike};

#[derive(Default, Clone, Serialize, Deserialize)]
pub struct Rules {
    pub week: Option<[[u32; 2]; 7]>,
    pub night: Option<[u32; 2]>,
    pub games: Vec<String>,
    pub alerts: [bool; 3],
    #[serde(default)]
    pub breaks: bool,
    #[serde(default)]
    pub phone: bool,
    #[serde(default)]
    pub clock: bool,
}
impl Rules {
    fn validate(&self) -> Result<()> {
        if let Some(w) = self.week {
            ensure!(w.iter().flatten().all(|n| (1..=1440).contains(n)));
        }
        if let Some([a, b]) = self.night {
            ensure!(a != b && a < 1440 && b < 1440);
        }
        ensure!(self.games.len() <= 32);
        for g in &self.games {
            ensure!(
                g.len() > 4
                    && g.len() <= 64
                    && g.ends_with(".exe")
                    && g.bytes()
                        .all(|c| c.is_ascii_alphanumeric() || b" ._()-".contains(&c))
            );
        }
        Ok(())
    }
    pub fn asleep(&self, m: u32) -> bool {
        self.night.is_some_and(|[a, b]| {
            if a < b {
                a <= m && m < b
            } else {
                m >= a || m < b
            }
        })
    }
}

use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct Budget {
    pub date: String,
    pub base: u32,
    #[serde(skip)]
    pub planned: Option<u32>,
    #[serde(skip)]
    pub sleeping: bool,
    pub reset_at: String,
    pub played: BTreeMap<String, BTreeMap<String, f64>>,
    pub bonus: f64,
    pub deducted: u64,
    pub used_seconds: f64,
    pub prior_seconds: f64,
    pub deadline: f64,
    pub requested: u32,
    pub request_id: Option<String>,
    pub reason: String,
    pub history: BTreeMap<String, u64>,
    #[serde(skip)]
    pub counting: bool,
}
pub fn today() -> String {
    chrono::Local::now().format("%Y-%m-%d").to_string()
}
pub fn now() -> f64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs_f64()
}
fn note(s: &str) -> Result<String> {
    ensure!(
        s.chars().count() <= 160 && !s.contains('\0'),
        "160 characters max"
    );
    Ok(s.split_whitespace().collect::<Vec<_>>().join(" "))
}
impl Budget {
    pub fn total(&self) -> u64 {
        (((self.planned.unwrap_or(self.base) as f64 + self.bonus) * 60.).round() as u64)
            .saturating_sub(self.deducted)
    }
    pub fn left(&self) -> u64 {
        if self.sleeping {
            return 0;
        }
        self.total().saturating_sub(self.used_seconds as u64)
    }
    pub fn reset(&mut self, day: &str) -> bool {
        if day == self.date {
            return false;
        }
        let mut history = std::mem::take(&mut self.history);
        if !self.date.is_empty() {
            history.insert(
                self.date.clone(),
                (self.prior_seconds + self.used_seconds) as u64,
            );
        }
        while history.len() > 29 {
            history.pop_first();
        }
        let mut played = std::mem::take(&mut self.played);
        played.retain(|k, _| history.contains_key(k));
        *self = Self {
            played,
            reset_at: chrono::Local::now().format("%Y-%m-%d %H:%M").to_string(),
            date: day.to_string(),
            base: self.base,
            history,
            ..Default::default()
        };
        true
    }
    pub fn tick(&mut self, secs: f64, on: bool) {
        if self.counting && self.left() > 0 && secs <= 5. {
            self.used_seconds = (self.used_seconds + secs).min(self.total() as f64);
        }
        self.counting = on && self.left() > 0;
    }
    pub fn grace(&self) -> u64 {
        (self.deadline - now()).ceil() as u64
    }
    fn status(&self) -> Value {
        json!({"day":self.date,"base":self.planned.unwrap_or(self.base),"defaultBase":self.base,"bonus":(self.bonus*100.).round()/100.,"deducted":self.deducted,"used":self.used_seconds as u64,"remaining":self.left(),"grace":self.grace(),"request_id":self.request_id,"requested":self.requested,"reason":self.reason})
    }
    fn ask(&mut self, n: u32, reason: &str) -> Result<()> {
        ensure!(n <= 1440, "0–1440");
        self.reason = if n == 0 { String::new() } else { note(reason)? };
        self.requested = n;
        self.request_id = (n > 0).then(|| uuid::Uuid::new_v4().simple().to_string());
        Ok(())
    }
    fn change(&mut self, op: &str, n: u32) -> Result<()> {
        ensure!((1..=1440).contains(&n), "1–1440");
        match op {
            "limit" => self.base = n,
            "subtract" => self.deducted += (n as u64 * 60).min(self.left()),
            "add" => {
                self.ask(0, "")?;
                self.bonus += n as f64 + (self.used_seconds - self.total() as f64).max(0.) / 60.;
            }
            _ => bail!("Unknown action"),
        }
        if self.left() > 0 {
            self.deadline = 0.
        }
        Ok(())
    }
}
#[derive(Deserialize)]
struct Backup {
    format: String,
    limits: [u32; 2],
    rules: Rules,
}
impl Backup {
    fn parse(raw: &str) -> Result<Self> {
        ensure!(raw.len() <= 8000);
        let b: Self = serde_json::from_str(raw)?;
        ensure!(b.format == "pcguardian-1" && b.limits.iter().all(|n| (1..=1440).contains(n)));
        b.rules.validate()?;
        Ok(b)
    }
}
pub struct Book {
    pub clock_event: Option<String>,
    pub rules: Rules,
    pub game: Option<String>,
    pub source: String,
    pub b: [Budget; 2],
    pub dir: PathBuf,
}
impl Book {
    pub fn load(dir: PathBuf) -> Result<Self> {
        let path = dir.join("rules.json");
        let rules: Rules = if path.exists() {
            serde_json::from_slice(&fs::read(path)?)?
        } else {
            Rules::default()
        };
        rules.validate()?;
        let mut x = Self {
            clock_event: None,
            rules,
            game: None,
            source: String::new(),
            dir,
            b: Default::default(),
        };
        for i in 0..2 {
            let p = x.path(i);
            x.b[i] = if p.exists() {
                serde_json::from_slice(&fs::read(p)?)?
            } else {
                Budget {
                    base: [180, 120][i],
                    ..Default::default()
                }
            };
            // Zero cannot be set through the admin API. Repair missing or zero legacy limits.
            if x.b[i].base == 0 {
                x.b[i].base = [180, 120][i];
                if x.b[i].date == today() {
                    x.save(i)?;
                }
            }
            if x.b[i].requested > 0 && x.b[i].request_id.is_none() {
                x.b[i].request_id = Some(uuid::Uuid::new_v4().simple().to_string());
            }
        }
        let pending = x.dir.join("restore-pending.json");
        if pending.exists() {
            let backup = Backup::parse(&fs::read_to_string(&pending)?)?;
            x.restore(backup)?;
        }
        x.roll()?;
        Ok(x)
    }
    fn restore(&mut self, b: Backup) -> Result<()> {
        for i in 0..2 {
            self.b[i].base = b.limits[i];
            self.save(i)?;
        }
        write(&self.dir.join("rules.json"), &serde_json::to_vec(&b.rules)?)?;
        self.rules = b.rules;
        fs::remove_file(self.dir.join("restore-pending.json"))?;
        Ok(())
    }
    fn path(&self, i: usize) -> PathBuf {
        self.dir.join(["usage.json", "games.json"][i])
    }
    pub fn save(&self, i: usize) -> Result<()> {
        write(&self.path(i), &serde_json::to_vec(&self.b[i])?)
    }
    pub fn roll(&mut self) -> Result<bool> {
        let day = today();
        let mut changed = false;
        for i in 0..2 {
            if self.b[i].date != day {
                let old = self.b[i].clone();
                self.b[i].reset(&day);
                if let Err(e) = self.save(i) {
                    self.b[i] = old;
                    return Err(e);
                }
                changed = true;
            }
        }
        let time = chrono::Local::now();
        self.apply(
            time.weekday().num_days_from_monday() as usize,
            time.hour() * 60 + time.minute(),
        );
        Ok(changed)
    }
    pub fn apply(&mut self, weekday: usize, m: u32) {
        for (i, b) in self.b.iter_mut().enumerate() {
            b.planned = self.rules.week.map(|w| w[weekday][i]);
            b.sleeping = i == 1 && self.rules.asleep(m);
            if b.left() > 0 {
                b.deadline = 0.;
            }
        }
    }
    fn reports(&self) -> Value {
        let today = chrono::Local::now().date_naive();
        let mut totals = BTreeMap::<String, [u64; 3]>::new();
        for (day, games) in &self.b[1].played {
            let Ok(date) = chrono::NaiveDate::parse_from_str(day, "%Y-%m-%d") else {
                continue;
            };
            let age = (today - date).num_days();
            for (name, seconds) in games {
                let counts = totals.entry(name.clone()).or_default();
                for (i, n) in [1, 7, 30].into_iter().enumerate() {
                    if (0..n).contains(&age) {
                        counts[i] += *seconds as u64;
                    }
                }
            }
        }
        let mut rows: Vec<_> = totals.into_iter().collect();
        rows.sort_by_key(|(_, n)| std::cmp::Reverse(n[2]));
        rows.truncate(32);
        // Leave room for budgets, request messages and history in the 16 KiB mobile protocol.
        while serde_json::to_vec(&rows).map_or(false, |data| data.len() > 6800) {
            rows.pop();
        }
        json!(rows)
    }
    pub fn ask(&mut self, i: usize, n: u32, s: &str) -> Result<()> {
        self.roll()?;
        let old = self.b[i].clone();
        self.b[i].ask(n, s)?;
        if let Err(e) = self.save(i) {
            self.b[i] = old;
            return Err(e);
        }
        Ok(())
    }
    fn status(&self) -> Value {
        let mut v = self.b[0].status();
        v["plus"] = json!({"features32":true,"clockEvent":self.clock_event,"canReset":true,"rules":self.rules,"game":self.game,"source":self.source,"reset":self.b[0].reset_at,"night":self.b[1].sleeping,"played":self.reports(),"version":update::VERSION});
        v["game"] = self.b[1].status();
        let days: BTreeSet<_> = self
            .b
            .iter()
            .flat_map(|b| b.history.keys().chain([&b.date]))
            .collect();
        v["history"] = Value::Array(
            days.iter()
                .rev()
                .take(30)
                .map(|day| {
                    let val = |b: &Budget| {
                        if day == &&b.date {
                            (b.prior_seconds + b.used_seconds) as u64
                        } else {
                            *b.history.get(*day).unwrap_or(&0)
                        }
                    };
                    json!([day, val(&self.b[0]), val(&self.b[1])])
                })
                .collect(),
        );
        v
    }
    pub fn command(&mut self, d: &Value) -> Result<(Value, Option<Value>)> {
        self.roll()?;
        let action = txt(d, "action");
        if action == "restore" {
            let raw = txt(d, "reply");
            let backup = Backup::parse(raw)?;
            write(&self.dir.join("restore-pending.json"), raw.as_bytes())?;
            self.restore(backup)?;
            self.roll()?;
            return Ok((self.status(), None));
        }
        if action == "rules" {
            let next: Rules = serde_json::from_str(txt(d, "reply"))?;
            next.validate()?;
            write(&self.dir.join("rules.json"), &serde_json::to_vec(&next)?)?;
            self.rules = next;
            self.roll()?;
            return Ok((self.status(), None));
        }
        if action == "status" {
            return Ok((self.status(), None));
        }
        let (op, id) = action.split_once(':').unwrap_or((action, ""));
        let i = usize::from(op.starts_with("game_"));
        let kind = op.strip_prefix("game_").unwrap_or(op);
        let n = u32::try_from(d["minutes"].as_u64().context("minutes")?)?;
        let reply = note(txt(d, "reply"))?;
        let old = self.b[i].clone();
        let mut decision = None;
        if matches!(kind, "refill" | "exhaust") {
            if id != old.date {
                let mut v = self.status();
                v["day_changed"] = json!(true);
                return Ok((v, None));
            }
            let b = &mut self.b[i];
            if kind == "refill" {
                b.prior_seconds += b.used_seconds;
                b.used_seconds = 0.;
                b.deducted = 0;
                b.bonus = 0.;
                b.ask(0, "")?;
                if !b.sleeping {
                    b.deadline = 0.;
                }
                b.reset_at = chrono::Local::now().format("%Y-%m-%d %H:%M").to_string();
            } else {
                b.deducted += b.total().saturating_sub(b.used_seconds as u64);
            }
            b.counting = false;
        } else if matches!(kind, "approve" | "reject") {
            if n == 0 || old.request_id.as_deref() != Some(id) || old.requested != n {
                let mut v = self.status();
                v["stale"] = json!(true);
                return Ok((v, None));
            }
            if kind == "approve" {
                self.b[i].change("add", n)?
            } else {
                self.b[i].ask(0, "")?
            }
            decision = Some(
                json!({"type":"decision","gaming":i==1,"accepted":kind=="approve","minutes":n,"reply":reply}),
            );
        } else {
            if kind == "subtract" && !id.is_empty() && id != old.date {
                let mut v = self.status();
                v["day_changed"] = json!(true);
                return Ok((v, None));
            }
            self.b[i].change(kind, n)?;
            if kind == "add" && old.requested > 0 {
                decision = Some(
                    json!({"type":"decision","gaming":i==1,"accepted":true,"minutes":n,"reply":reply}),
                );
            }
        }
        if let Err(e) = self.save(i) {
            self.b[i] = old;
            return Err(e);
        }
        let mut v = self.status();
        if kind == "subtract" {
            v["removed"] = json!(self.b[i].deducted - old.deducted)
        }
        Ok((v, decision))
    }
}
