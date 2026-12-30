use crate::*;
use base64::{engine::general_purpose::URL_SAFE_NO_PAD as B, Engine};
use ring::{
    rand::SystemRandom,
    signature::{RsaKeyPair, RSA_PKCS1_SHA256},
};
use std::io::Cursor;
fn tokens(dir: &Path) -> PathBuf {
    dir.join("phones.json")
}
pub fn register(dir: &Path, req: &Value) -> Result<Value> {
    let token = txt(req, "token");
    ensure!(
        (32..=4096).contains(&token.len())
            && token
                .bytes()
                .all(|c| c.is_ascii_alphanumeric() || b"_-:.".contains(&c))
    );
    let mut list: Vec<String> = serde_json::from_value(read(&tokens(dir))).unwrap_or_default();
    list.retain(|s| s != token);
    if req["action"] == "subscribe" {
        ensure!(dir.join("fcm.json").exists(), "Missing sender");
        let old = txt(req, "previous");
        list.retain(|s| s != old);
        ensure!(list.len() < 8);
        list.push(token.into());
    }
    write(&tokens(dir), &serde_json::to_vec(&list)?)?;
    Ok(json!({"registered":true}))
}
fn access(k: &Value) -> Result<String> {
    let now = budget::now() as u64;
    let header = B.encode(br#"{"alg":"RS256","typ":"JWT"}"#);
    let url = "https://oauth2.googleapis.com/token";
    let claims = json!({"iss":txt(k,"client_email"),"scope":"https://www.googleapis.com/auth/firebase.messaging","aud":url,"iat":now,"exp":now+1800});
    let data = format!("{}.{}", header, B.encode(claims.to_string()));
    let der = rustls_pemfile::private_key(&mut Cursor::new(txt(k, "private_key").as_bytes()))?
        .context("key")?;
    let key = RsaKeyPair::from_pkcs8(der.secret_der()).map_err(|_| anyhow!("key"))?;
    let mut sig = vec![0; key.public().modulus_len()];
    key.sign(
        &RSA_PKCS1_SHA256,
        &SystemRandom::new(),
        data.as_bytes(),
        &mut sig,
    )
    .map_err(|_| anyhow!("sign"))?;
    let body = format!(
        "grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer&assertion={data}.{}",
        B.encode(sig)
    );
    let mut response = ureq::post(url)
        .config()
        .timeout_global(Some(Duration::from_secs(12)))
        .build()
        .header("Content-Type", "application/x-www-form-urlencoded")
        .send(body.as_str())?;
    let value: Value = serde_json::from_slice(&response.body_mut().read_to_vec()?)?;
    Ok(value["access_token"].as_str().context("oauth")?.to_owned())
}
fn message(token: &str, id: &str, game: bool, n: u32, decision: Option<bool>) -> Value {
    let kind = if game { "Oyun" } else { "Normal kullanım" };
    let title = if decision.is_none() {
        "Ek süre talebi"
    } else {
        "Talep sonuçlandı"
    };
    let body = match decision {
        None => format!("{kind} · {n} dk"),
        Some(true) => format!("{kind} · {n} dk eklendi"),
        Some(false) => format!("{kind} · Reddedildi"),
    };
    let mut aps = json!({"alert":{"title":title,"body":body},"sound":"default"});
    if decision.is_none() {
        aps["category"] = json!("GUARDIAN")
    }
    json!({"message":{"token":token,"data":{"id":id,"game":game.to_string(),"minutes":n.to_string(),"kind":if decision.is_none(){"ask"}else{"done"},"title":title,"body":body},
 "android":{"priority":"high","ttl":"300s","collapse_key":kind},
 "apns":{"headers":{"apns-push-type":"alert","apns-priority":"10","apns-expiration":((budget::now() as u64)+300).to_string(),"apns-collapse-id":if game{"game"}else{"everyday"}},"payload":{"aps":aps}}}})
}
pub fn notify(env: &Env, id: String, game: bool, n: u32, decision: Option<bool>) {
    if env.testing || id.is_empty() || n == 0 {
        return;
    }
    broadcast(env, move |token| message(token, &id, game, n, decision))
}
fn activity_message(token: &str, title: &str, body: &str) -> Value {
    json!({"message":{"token":token,"data":{"kind":"activity","title":title,"body":body},
 "android":{"priority":"high","ttl":"120s","collapse_key":"activity"},
 "apns":{"headers":{"apns-push-type":"alert","apns-priority":"10","apns-expiration":((budget::now() as u64)+120).to_string(),"apns-collapse-id":"activity"},"payload":{"aps":{"alert":{"title":title,"body":body},"sound":"default"}}}}})
}
pub fn activity(env: &Env, title: &str, body: String) {
    if env.testing {
        return;
    }
    let title = title.to_string();
    broadcast(env, move |token| activity_message(token, &title, &body))
}
fn broadcast(env: &Env, build: impl Fn(&str) -> Value + Send + 'static) {
    let dir = env.dir.clone();
    if !tokens(&dir).exists() {
        return;
    }
    let tx = env.tx.clone();
    thread::spawn(move || {
        let run = || -> Result<()> {
            let list: Vec<String> = serde_json::from_value(read(&tokens(&dir)))?;
            if list.is_empty() {
                return Ok(());
            }
            let k = read(&dir.join("fcm.json"));
            let project = txt(&k, "project_id");
            ensure!(
                !project.is_empty()
                    && project
                        .bytes()
                        .all(|c| c.is_ascii_alphanumeric() || c == b'-')
            );
            let bearer = format!("Bearer {}", access(&k)?);
            let url = format!("https://fcm.googleapis.com/v1/projects/{project}/messages:send");
            let mut failed = false;
            for token in list {
                let req = build(&token).to_string();
                if ureq::post(&url)
                    .config()
                    .timeout_global(Some(Duration::from_secs(10)))
                    .build()
                    .header("Authorization", &bearer)
                    .header("Content-Type", "application/json")
                    .send(req.as_str())
                    .is_err()
                {
                    failed = true;
                }
            }
            ensure!(!failed);
            Ok(())
        };
        if run().is_err() {
            let _ = tx.send(Event::PushFailed);
        }
    });
}
#[test]
fn payload() {
    let activity = activity_message("test", "Game", "Minecraft");
    assert_eq!(activity["message"]["data"]["kind"], "activity");
    assert!(activity["message"]["apns"]["payload"]["aps"]["category"].is_null());
    let v = message("test", "abc", true, 15, None);
    assert_eq!(
        v["message"]["apns"]["payload"]["aps"]["category"],
        "GUARDIAN"
    );
    assert_eq!(v["message"]["data"]["id"], "abc");
    assert!(
        message("test", "abc", false, 15, Some(true))["message"]["apns"]["payload"]["aps"]
            ["category"]
            .is_null()
    );
}
