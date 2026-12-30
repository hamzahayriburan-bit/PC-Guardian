use super::*;
fn folder() -> PathBuf {
    let p = std::env::temp_dir().join(uuid::Uuid::new_v4().simple().to_string());
    fs::create_dir_all(&p).unwrap();
    p
}
#[test]
fn compatible_records() -> Result<()> {
    let dir = folder();
    write(&dir.join("usage.json"),serde_json::to_string(&json!({"date":budget::today(),"used_seconds":14.5,"base":60,"bonus":15.0,"deducted":60,"history":{"2024-01-01":30}}))?.as_bytes())?;
    let mut b = budget::Book::load(dir.clone())?;
    assert_eq!(b.b[0].left(), 4426);
    assert_eq!(
        b.command(&json!({"action":"status"}))?.0["history"][1][1],
        30
    );
    let original = b.b[0].left();
    b.command(&json!({"action":"game_add","minutes":30}))?;
    b.command(&json!({"action":"game_subtract","minutes":10}))?;
    assert_eq!(b.b[1].left(), 8400);
    assert_eq!(b.b[0].left(), original);
    let c = budget::Book::load(dir.clone())?;
    assert_eq!(c.b[1].left(), 8400);
    fs::remove_dir_all(dir)?;
    Ok(())
}
#[test]
fn sleep_idle_and_reset() -> Result<()> {
    let mut b = budget::Budget {
        base: 1,
        ..Default::default()
    };
    b.reset("2026-01-01");
    b.tick(0., true);
    b.tick(1., false);
    b.tick(10., true);
    b.tick(7., true);
    b.tick(1., true);
    assert_eq!(b.left(), 58);
    b.bonus = 1.;
    b.deducted = 2;
    b.requested = 10;
    b.deadline = 12.;
    b.reset("2026-01-02");
    assert_eq!(b.left(), 60);
    assert_eq!(b.history["2026-01-01"], 2);
    assert_eq!(b.requested, 0);
    assert_eq!(b.deadline, 0.);
    Ok(())
}
#[test]
fn mobile_network() {
    for ip in ["100.64.0.1", "100.127.255.254", "192.168.1.4"] {
        assert!(net::valid(ip, &"a".repeat(32)));
    }
    for ip in ["100.63.255.255", "100.128.0.0", "8.8.8.8"] {
        assert!(!net::valid(ip, &"a".repeat(32)));
    }
}
#[test]
fn request_idempotent() -> Result<()> {
    let dir = folder();
    let mut b = budget::Book::load(dir.clone())?;
    b.ask(1, 20, "son maç")?;
    let req = json!({"action":format!("game_approve:{}",b.b[1].request_id.clone().unwrap()),"minutes":20,"reply":"tamam"});
    assert_eq!(b.command(&req)?.1.unwrap()["reply"], "tamam");
    assert_eq!(b.command(&req)?.0["stale"], true);
    assert_eq!(b.b[1].left(), 8400);
    assert_eq!(
        b.command(&json!({"action":"subtract:2000-01-01","minutes":30}))?
            .0["day_changed"],
        true
    );
    assert_eq!(b.b[0].left(), 10800);
    b.ask(0, 12, "ok")?;
    let reject =
        json!({"action":format!("reject:{}",b.b[0].request_id.clone().unwrap()),"minutes":12});
    assert_eq!(b.command(&reject)?.1.unwrap()["accepted"], false);
    assert_eq!(b.b[0].requested, 0);
    fs::remove_dir_all(dir)?;
    Ok(())
}
#[test]
fn lan_tls() -> Result<()> {
    let _ = rustls::crypto::ring::default_provider().install_default();
    let dir = folder();
    let password = "örnek-deneme-2026";
    let auth = net::setup(&dir, password)?;
    let mut login = net::Login {
        ip: "127.0.0.1".into(),
        code: txt(&auth, "code").into(),
        password: password.into(),
    };
    let port = net::serve(&dir, auth, 0, |_| {
        Ok(json!({"remaining":2,"game":{"remaining":3}}))
    })?;
    assert_eq!(
        login.request("status", 0, "", port)?["game"]["remaining"],
        3
    );
    login.password = "wrong".into();
    assert!(login.request("status", 0, "", port).is_err());
    login.code = "0".repeat(32);
    assert!(login.request("status", 0, "", port).is_err());
    assert!(!net::valid("8.8.8.8", &login.code));
    fs::remove_dir_all(dir)?;
    Ok(())
}
#[test]
fn version_guard() {
    assert!(update::ver("3.0.1").unwrap() > update::ver("2.99.99").unwrap());
    assert!(update::ver("../3.0.1").is_err());
    assert!(update::verify(br#"{"version":"4.0.0","sha256":"00","signature":"ff"}"#).is_err());
}
#[test]
fn compat_fixture() -> Result<()> {
    let Some(dir) = std::env::var_os("PCG_TEST_DIR").map(PathBuf::from) else {
        return Ok(());
    };
    let _ = rustls::crypto::ring::default_provider().install_default();
    let auth = read(&dir.join("remote.json"));
    let secret = "compat-password-123";
    let login = net::Login {
        ip: "127.0.0.1".into(),
        code: txt(&auth, "code").into(),
        password: secret.into(),
    };
    let port = std::env::var("PCG_PORT")?.parse()?;
    assert_eq!(login.request("status", 0, "", port)?["remaining"], 10800);
    let port = net::serve(&dir, auth, 0, |_| {
        Ok(json!({"remaining":42,"game":{"remaining":3}}))
    })?;
    fs::write(dir.join("port"), port.to_string())?;
    for _ in 0..150 {
        if dir.join("done").exists() {
            return Ok(());
        }
        thread::sleep(Duration::from_millis(100))
    }
    bail!("missing v2 acknowledgement")
}

#[test]
fn signed_update_format() -> Result<()> {
    let Some(path) = std::env::var_os("GUARDIAN_TEST_MANIFEST") else {
        return Ok(());
    };
    let raw = fs::read(path)?;
    let (v, _) = update::verify(&raw)?;
    assert!(update::ver(&v)? < update::ver(update::VERSION)?);
    let mut altered: Value = serde_json::from_slice(&raw)?;
    altered["version"] = json!("4.0.0");
    assert!(update::verify(&serde_json::to_vec(&altered)?).is_err());
    Ok(())
}
#[test]
fn active_game_clock() {
    let mut pair = [
        budget::Budget {
            base: 180,
            ..Default::default()
        },
        budget::Budget {
            base: 120,
            ..Default::default()
        },
    ];
    for _ in 0..4 {
        pair[0].tick(1., false);
        pair[1].tick(1., true)
    }
    assert_eq!(pair[0].left(), 10800);
    assert_eq!(pair[1].left(), 7197);
}
#[test]
fn extra_time_after_lower_limit() -> Result<()> {
    let dir = folder();
    let mut b = budget::Book::load(dir.clone())?;
    b.b[0].used_seconds = 6000.;
    b.command(&json!({"action":"limit","minutes":30}))?;
    b.command(&json!({"action":"add","minutes":10}))?;
    assert_eq!(b.b[0].left(), 600);
    fs::remove_dir_all(dir)?;
    Ok(())
}

#[test]
fn separate_phone_subscriptions() -> Result<()> {
    let dir = folder();
    let a = "a".repeat(128);
    let b = "b".repeat(128);
    let c = "c".repeat(128);
    let add = |token: &str, previous: &str| {
        push::register(
            &dir,
            &json!({"action":"subscribe","token":token,"previous":previous}),
        )
    };
    assert!(add(&a, "").is_err());
    fs::write(dir.join("fcm.json"), b"{}")?;
    add(&a, "")?;
    add(&b, "")?;
    add(&b, "")?;
    let list = || read(&dir.join("phones.json"));
    assert_eq!(list(), json!([a, b]));
    add(&c, &a)?;
    assert_eq!(list(), json!([b, c]));
    push::register(&dir, &json!({"action":"unsubscribe","token":b}))?;
    assert_eq!(list(), json!([c]));
    fs::remove_dir_all(dir)?;
    Ok(())
}

#[test]
fn minecraft_java_detection() {
    use win::minecraft_window as mc;
    let runtime =
        r"C:\Users\Player\curseforge\minecraft\Install\runtime\java-runtime-delta\bin\javaw.exe";
    assert!(mc(runtime, "All the Mods 10", "GLFW30"));
    assert!(mc(
        "java.exe",
        "Minecraft* 1.21.1 - Multiplayer (3rd-party Server)",
        "GLFW30"
    ));
    assert!(mc("javaw.exe", "Minecraft 1.12.2", "LWJGL"));
    assert!(mc("javaw.exe", "Minecraft 1.7.10", "SunAwtFrame"));
    for (exe, title, class) in [
        ("chrome.exe", "Minecraft", "GLFW30"),
        ("javaw.exe", "Minecraft server", "SunAwtFrame"),
        ("java.exe", "Other game", "GLFW30"),
        (runtime, "Minecraft Launcher", "GLFW30"),
        ("javaw.exe", "Minecraft", "ConsoleWindowClass"),
        ("CurseForge.exe", "Minecraft", "Chrome_WidgetWin_1"),
    ] {
        assert!(!mc(exe, title, class), "{title}");
    }
}

#[test]
fn minecraft_switches_budgets() {
    let mut pair = [
        budget::Budget {
            base: 180,
            ..Default::default()
        },
        budget::Budget {
            base: 120,
            ..Default::default()
        },
    ];
    let mut tick = |title: &str| {
        let mode = usize::from(win::minecraft_window("javaw.exe", title, "GLFW30"));
        for (i, b) in pair.iter_mut().enumerate() {
            b.tick(1., i == mode);
        }
        [pair[0].left(), pair[1].left()]
    };
    tick("");
    assert_eq!(tick("Minecraft 1.21"), [10799, 7200]);
    for i in 1..=10 {
        assert_eq!(tick("Minecraft 1.21"), [10799, 7200 - i]);
    }
    assert_eq!(tick(""), [10799, 7189]);
    assert_eq!(tick(""), [10798, 7189]);
}
#[test]
fn window_probe() {
    if std::env::var_os("PCG_MINECRAFT_FIXTURE").is_some() {
        let mut d = win::Detector::fixture();
        assert_eq!(d.detect(&[]).as_deref(), Some("Minecraft Java"));
        std::thread::sleep(Duration::from_millis(2200));
        assert_eq!(d.detect(&[]).as_deref(), Some("Minecraft Java"));
        std::thread::sleep(Duration::from_millis(2500));
        assert_eq!(d.detect(&[]), None);
    }
}

#[test]
fn next_boot_restores_daily_limits() -> Result<()> {
    let dir = folder();
    for (file, base) in [("usage.json", 75), ("games.json", 90)] {
        write(
            &dir.join(file),
            &serde_json::to_vec(
                &json!({"date":"2020-01-01","base":base,"used_seconds":base*60,"bonus":15,"deducted":900,"deadline":123,"requested":30}),
            )?,
        )?;
    }
    let mut x = budget::Book::load(dir.clone())?;
    for (b, n) in x.b.iter().zip([4500, 5400]) {
        assert_eq!(b.left(), n);
        assert_eq!(b.history["2020-01-01"], n);
        assert_eq!(b.requested, 0);
        assert_eq!(b.deadline, 0.);
    }
    x.b[0].used_seconds = 4500.;
    x.save(0)?;
    assert_eq!(budget::Book::load(dir.clone())?.b[0].left(), 0);
    fs::remove_dir_all(dir)?;
    Ok(())
}
#[test]
fn missing_or_zero_limits_recover() -> Result<()> {
    let dir = folder();
    write(
        &dir.join("usage.json"),
        br#"{"date":"2020-01-01","base":0}"#,
    )?;
    write(
        &dir.join("games.json"),
        &serde_json::to_vec(&json!({"date":budget::today(),"used_seconds":100}))?,
    )?;
    let x = budget::Book::load(dir.clone())?;
    assert_eq!(x.b[0].left(), 10800);
    assert_eq!(x.b[1].left(), 7100);
    fs::remove_dir_all(dir)?;
    Ok(())
}

#[test]
fn weekly_and_night_rules() -> Result<()> {
    let dir = folder();
    let mut book = budget::Book::load(dir.clone())?;
    let mut week = [[60, 45]; 7];
    week[6] = [90, 120];
    let cmd = |night: [u32; 2]| json!({"action":"rules","reply":json!({"games":["game.exe"],"alerts":[true,false,true],"week":week,"night":night}).to_string()});
    book.command(&cmd([1320, 420]))?;
    assert!(book.command(&cmd([450, 450])).is_err());
    let mut b = budget::Book::load(dir.clone())?;
    b.apply(6, 1320);
    assert_eq!(b.b[0].left(), 5400);
    assert_eq!(b.b[1].left(), 0);
    b.apply(0, 419);
    assert_eq!(b.b[1].left(), 0);
    b.apply(0, 420);
    assert_eq!(b.b[1].left(), 2700);
    assert_eq!(b.b[0].base, 180);
    assert_eq!(b.rules.games, ["game.exe"]);
    b.b[1]
        .played
        .entry(budget::today())
        .or_default()
        .insert("Minecraft".into(), 80.);
    let (v, _) = b.command(&json!({"action":"status"}))?;
    assert_eq!(v["plus"]["played"][0][1], json!([80, 80, 80]));
    fs::remove_dir_all(dir)?;
    Ok(())
}

#[test]
fn schedule_over_tls_and_custom_detector() -> Result<()> {
    let _ = rustls::crypto::ring::default_provider().install_default();
    let dir = folder();
    let password = "local-test-310";
    let auth = net::setup(&dir, password)?;
    let login = net::Login {
        ip: "127.0.0.1".into(),
        code: txt(&auth, "code").into(),
        password: password.into(),
    };
    let state = std::sync::Mutex::new(budget::Book::load(dir.clone())?);
    let port = net::serve(&dir, auth, 0, move |v| {
        Ok(state.lock().unwrap().command(&v)?.0)
    })?;
    let exe = std::env::current_exe()?
        .file_name()
        .unwrap()
        .to_string_lossy()
        .to_lowercase();
    let mut rules = json!({"phone":false,"breaks":false,"clock":false,"week":[[80,60],[80,60],[80,60],[80,60],[80,60],[110,90],[110,90]],"night":null,"alerts":[true,true,false],"games":[exe]});
    assert_eq!(
        login.request("rules", 1, &rules.to_string(), port)?["plus"]["rules"],
        rules
    );
    rules["games"] = json!(["../invalid.exe"]);
    assert!(login.request("rules", 1, &rules.to_string(), port).is_err());
    let book = budget::Book::load(dir.clone())?;
    assert_eq!(book.rules.games, [exe.clone()]);
    let mut detector = win::Detector::fixture();
    assert_eq!(detector.detect(&book.rules.games), Some(exe.clone()));
    let v = login.request("game_add", 15, "", port)?;
    assert_eq!(v["game"]["bonus"], 15.);
    assert_eq!(v["plus"]["rules"]["games"][0], exe);
    fs::remove_dir_all(dir)?;
    Ok(())
}

#[test]
fn reset_only_selected_budget_and_keep_history() -> Result<()> {
    let dir = folder();
    let mut b = budget::Book::load(dir.clone())?;
    b.b[1].used_seconds = 600.;
    b.b[1].bonus = 15.;
    b.b[1].deducted = 120;
    b.ask(1, 10, "test")?;
    let call = |op: &str| json!({"action":format!("{op}:{}",budget::today()),"minutes":1});
    assert_eq!(
        b.command(&json!({"action":"game_refill:2000-01-01","minutes":1}))?
            .0["day_changed"],
        true
    );
    assert_eq!(b.b[1].used_seconds, 600.);
    let v = b.command(&call("game_refill"))?.0;
    assert_eq!(v["history"][0][2], 600);
    assert_eq!(v["game"]["remaining"], 7200);
    assert_eq!(v["game"]["requested"], 0);
    assert_eq!(b.command(&call("exhaust"))?.0["remaining"], 0);
    let mut x = budget::Book::load(dir.clone())?;
    assert_eq!(x.b[0].left(), 0);
    assert_eq!(x.b[1].left(), 7200);
    assert_eq!(x.command(&call("refill"))?.0["remaining"], 10800);
    x.b[1].reset("2099-01-01");
    assert_eq!(x.b[1].history[&budget::today()], 600);
    fs::remove_dir_all(dir)?;
    Ok(())
}

#[test]
fn breaks_and_clock_jumps() {
    let mut r = client::Reminders::default();
    for i in 0..3599 {
        assert_eq!(r.sample(true, true, 1., i as f64, i as f64), (false, false));
    }
    assert_eq!(r.sample(true, true, 1., 3599., 3599.), (true, false));
    assert_eq!(r.sample(true, false, 3600., 7199., 7199.), (false, false));
    assert_eq!(r.sample(true, false, 1., 6910., 7200.), (false, true));
    assert_eq!(r.sample(true, false, 1., 6911., 7201.), (false, false));
}
#[test]
fn restore_preserves_usage_and_checks_limits() -> Result<()> {
    let dir = folder();
    let mut b = budget::Book::load(dir.clone())?;
    b.b[0].used_seconds = 600.;
    let command = |minutes| json!({"action":"restore","reply":json!({"format":"pcguardian-1","rules":budget::Rules::default(),"limits":[minutes,42]}).to_string()});
    assert!(b.command(&command(0)).is_err());
    assert_eq!(b.b[0].base, 180);
    b.command(&command(95))?;
    let loaded = budget::Book::load(dir.clone())?;
    assert_eq!(loaded.b[0].left(), 85 * 60);
    assert_eq!(loaded.b[1].base, 42);
    fs::remove_dir_all(dir)?;
    Ok(())
}

#[test]
fn restore_after_interruption_and_old_rules() -> Result<()> {
    let dir = folder();
    let old = json!({"week":null,"night":null,"games":[],"alerts":[false,false,false]});
    write(&dir.join("rules.json"), &serde_json::to_vec(&old)?)?;
    let b = budget::Book::load(dir.clone())?;
    assert!(!b.rules.phone && !b.rules.breaks && !b.rules.clock);
    let backup = json!({"format":"pcguardian-1","limits":[90,45],"rules":old});
    write(
        &dir.join("restore-pending.json"),
        &serde_json::to_vec(&backup)?,
    )?;
    let b = budget::Book::load(dir.clone())?;
    assert_eq!(b.b[0].base, 90);
    assert_eq!(b.b[1].base, 45);
    assert!(!dir.join("restore-pending.json").exists());
    fs::remove_dir_all(dir)?;
    Ok(())
}
