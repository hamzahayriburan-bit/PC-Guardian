use crate::*;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct Budget {
    pub date: String,
    pub base: u32,
    pub bonus: f64,
    pub deducted: u64,
    pub used_seconds: f64,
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
        (((self.base as f64 + self.bonus) * 60.).round() as u64).saturating_sub(self.deducted)
    }
    pub fn left(&self) -> u64 {
        self.total().saturating_sub(self.used_seconds as u64)
    }
    pub fn reset(&mut self, day: &str) -> bool {
        if day == self.date {
            return false;
        }
        let mut history = std::mem::take(&mut self.history);
        if !self.date.is_empty() {
            history.insert(self.date.clone(), self.used_seconds as u64);
        }
        while history.len() > 29 {
            history.pop_first();
        }
        *self = Self {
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
        json!({"day":self.date,"base":self.base,"bonus":(self.bonus*100.).round()/100.,"deducted":self.deducted,"used":self.used_seconds as u64,"remaining":self.left(),"grace":self.grace(),"request_id":self.request_id,"requested":self.requested,"reason":self.reason})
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
pub struct Book {
    pub b: [Budget; 2],
    pub dir: PathBuf,
}
impl Book {
    pub fn load(dir: PathBuf) -> Result<Self> {
        let mut x = Self {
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
        x.roll()?;
        Ok(x)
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
        Ok(changed)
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
                            b.used_seconds as u64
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
        if matches!(kind, "approve" | "reject") {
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
