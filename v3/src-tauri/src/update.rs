use crate::*;
use std::process::Command;
const KEY: &str = "9aa360cc8fd8c58c93d9975fff2d7398622fd27121ad302a8d65fd598e34b943";
const URL: &str = "https://raw.githubusercontent.com/hamzahayriburan-bit/PC-Guardian/updates/";
pub const VERSION: &str = env!("CARGO_PKG_VERSION");
pub fn exe(admin: bool) -> &'static str {
    if admin {
        "Yonetici.exe"
    } else {
        "PC Guardian.exe"
    }
}
fn root() -> PathBuf {
    local().join("Programs/PCGuardian")
}
pub fn auto() -> PathBuf {
    root().join("automatic")
}
pub fn ver(s: &str) -> Result<[u32; 3]> {
    let values = s
        .split('.')
        .map(|x| x.parse::<u32>())
        .collect::<std::result::Result<Vec<_>, _>>()?;
    ensure!(values.len() == 3 && format!("{}.{}.{}", values[0], values[1], values[2]) == s);
    Ok([values[0], values[1], values[2]])
}
pub fn verify(raw: &[u8]) -> Result<(String, String)> {
    let data: Value = serde_json::from_slice(raw)?;
    let v = txt(&data, "version");
    ver(v)?;
    let hash = txt(&data, "sha256");
    let key = ring::signature::UnparsedPublicKey::new(&ring::signature::ED25519, hex::decode(KEY)?);
    ensure!(
        key.verify(
            format!("PCGuardian/{v}/{hash}").as_bytes(),
            &hex::decode(txt(&data, "signature"))?
        )
        .is_ok(),
        "Signature"
    );
    Ok((v.into(), hash.into()))
}
fn complete(p: &Path) -> bool {
    [exe(true), exe(false), "_internal/config.json"]
        .iter()
        .all(|x| p.join(x).is_file())
}
pub fn seen(admin: bool) -> PathBuf {
    root().join(if admin {
        "admin-version"
    } else {
        "client-version"
    })
}
pub fn first_launch(admin: bool) -> bool {
    let Ok(raw) = fs::read(root().join("current.json")) else {
        return false;
    };
    verify(&raw).is_ok_and(|(v, _)| v == VERSION)
        && std::env::current_exe().is_ok_and(|p| p == root().join(VERSION).join(exe(admin)))
        && fs::read_to_string(seen(admin)).ok().as_deref() != Some(VERSION)
}
pub fn ready() -> Option<String> {
    let (v, _) = verify(&fs::read(root().join("current.json")).ok()?).ok()?;
    (ver(&v).ok()? > ver(VERSION).ok()? && complete(&root().join(&v))).then_some(v)
}
pub fn launch(v: &str, admin: bool, auto: bool) -> Result<()> {
    ensure!(ready().as_deref() == Some(v));
    let mut cmd = Command::new(root().join(v).join(exe(admin)));
    if admin {
        cmd.arg("--admin");
        if auto {
            cmd.arg("--auto-panel");
        }
    }
    cmd.spawn()?;
    Ok(())
}
pub fn install(admin: bool) -> Result<PathBuf> {
    let dir = root().join(VERSION);
    if !complete(&dir) || !dir.join("WebView2Loader.dll").exists() {
        fs::create_dir_all(&dir)?;
        let me = std::env::current_exe()?;
        let loader = dir.join("WebView2Loader.dll");
        if !loader.exists() {
            fs::copy(me.parent().unwrap().join("WebView2Loader.dll"), loader)?;
        }
        for role in [true, false] {
            let dest = dir.join(exe(role));
            if !dest.exists() {
                fs::copy(&me, dest)?;
            }
        }
        fs::create_dir_all(dir.join("_internal"))?;
        write(
            &dir.join("_internal/config.json"),
            include_bytes!("../config.json"),
        )?;
    }
    Ok(dir.join(exe(admin)))
}
fn get(name: &str, limit: u64) -> Result<Vec<u8>> {
    Ok(ureq::get(format!("{URL}{name}"))
        .config()
        .timeout_global(Some(Duration::from_secs(100)))
        .build()
        .call()?
        .body_mut()
        .with_config()
        .limit(limit)
        .read_to_vec()?)
}
pub fn check() -> Result<Option<String>> {
    if let Some(v) = ready() {
        return Ok(Some(v));
    }
    let raw = get("latest.json", 4096)?;
    let (v, hash) = verify(&raw)?;
    if ver(&v)? <= ver(VERSION)? {
        return Ok(None);
    }
    let bytes = get(&format!("PCGuardian-{v}.zip"), 100_000_000)?;
    ensure!(hex::encode(ring::digest::digest(&ring::digest::SHA256, &bytes)) == hash);
    let temp = root().join(uuid::Uuid::new_v4().simple().to_string());
    fs::create_dir_all(&temp)?;
    let result = (|| -> Result<()> {
        let mut z = zip::ZipArchive::new(std::io::Cursor::new(bytes))?;
        for i in 0..z.len() {
            let f = z.by_index(i)?;
            ensure!(
                f.enclosed_name().is_some()
                    && !f.is_symlink()
                    && f.name().starts_with("PC Guardian/")
                    && !f.name().contains(['\\', ':'])
            );
        }
        z.extract(&temp)?;
        let app = temp.join("PC Guardian");
        ensure!(complete(&app));
        ensure!(read(&app.join("_internal/config.json"))["version"] == v);
        for role in [true, false] {
            ensure!(Command::new(app.join(exe(role)))
                .arg("--self-test")
                .status()?
                .success());
        }
        let dest = root().join(&v);
        if !dest.exists() {
            fs::rename(app, &dest)?;
        }
        ensure!(complete(&dest));
        write(&root().join("current.json"), &raw)
    })();
    let _ = fs::remove_dir_all(&temp);
    result?;
    Ok(Some(v))
}
