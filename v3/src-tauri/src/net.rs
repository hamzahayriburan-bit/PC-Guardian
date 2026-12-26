use crate::*;
use ring::{
    digest::{digest, SHA256},
    pbkdf2,
};
use rustls::{
    client::danger::*, crypto, pki_types::*, DigitallySignedStruct, Error, SignatureScheme,
};
use std::{
    io::{Read, Write},
    net::{Ipv4Addr, TcpListener, TcpStream, UdpSocket},
    num::NonZeroU32,
};
pub const PORT: u16 = 47836;
fn local(ip: Ipv4Addr) -> bool {
    ip.is_private() || ip.is_loopback() || tail(ip)
}
pub fn tail(ip: Ipv4Addr) -> bool {
    let [a, b, _, _] = ip.octets();
    a == 100 && (64..=127).contains(&b)
}
pub fn valid(ip: &str, code: &str) -> bool {
    ip.parse().is_ok_and(local) && code.len() == 32 && code.bytes().all(|x| x.is_ascii_hexdigit())
}
const QUERY: &[u8] = b"PCGuardian-v9-discovery";
const PREFIX: &str = "PCGuardian-v9-device:";
pub fn find() -> Result<Value> {
    let sock = UdpSocket::bind(("0.0.0.0", 0))?;
    sock.set_broadcast(true)?;
    sock.send_to(QUERY, ("255.255.255.255", PORT))?;
    let mut data = json!({});
    let start = Instant::now();
    let mut buf = [0; 256];
    while start.elapsed() < Duration::from_millis(1200) {
        sock.set_read_timeout(Some(Duration::from_millis(200)))?;
        if let Ok((n, a)) = sock.recv_from(&mut buf) {
            if let Some(code) = std::str::from_utf8(&buf[..n])
                .unwrap_or("")
                .strip_prefix(PREFIX)
            {
                let ip = a.ip().to_string();
                if a.port() == PORT && valid(&ip, code) {
                    data[code] = json!(ip)
                }
            }
        }
    }
    Ok(data)
}
pub fn ips() -> Vec<String> {
    use std::net::ToSocketAddrs;
    (
        std::env::var("COMPUTERNAME").unwrap_or_default().as_str(),
        0,
    )
        .to_socket_addrs()
        .into_iter()
        .flatten()
        .filter_map(|a| match a.ip() {
            std::net::IpAddr::V4(v) if v.is_private() || tail(v) => Some(v.to_string()),
            _ => None,
        })
        .collect()
}
fn fingerprint(cert: &[u8]) -> String {
    hex::encode(&digest(&SHA256, cert).as_ref()[..16])
}
fn rounds() -> NonZeroU32 {
    NonZeroU32::new(600000).unwrap()
}
pub fn authorize(auth: &Value, password: &str) -> bool {
    let Ok(salt) = hex::decode(txt(auth, "salt")) else {
        return false;
    };
    let Ok(hash) = hex::decode(txt(auth, "verifier")) else {
        return false;
    };
    hash.len() == 32
        && password.len() <= 256
        && pbkdf2::verify(
            pbkdf2::PBKDF2_HMAC_SHA256,
            rounds(),
            &salt,
            password.as_bytes(),
            &hash,
        )
        .is_ok()
}
pub fn setup(dir: &Path, password: &str) -> Result<Value> {
    ensure!(
        password.chars().count() >= 12 && password.len() <= 256,
        "12–256"
    );
    ensure!(!dir.join("remote.json").exists());
    let c = rcgen::generate_simple_self_signed(vec!["localhost".into()])?;
    let salt = uuid::Uuid::new_v4();
    let mut key = [0u8; 32];
    pbkdf2::derive(
        pbkdf2::PBKDF2_HMAC_SHA256,
        rounds(),
        salt.as_bytes(),
        password.as_bytes(),
        &mut key,
    );
    let auth = json!({"salt":salt.simple().to_string(),"verifier":hex::encode(key),"code":fingerprint(c.cert.der())});
    write(
        &dir.join("device.pem"),
        format!("{}{}", c.key_pair.serialize_pem(), c.cert.pem()).as_bytes(),
    )?;
    write(&dir.join("remote.json"), &serde_json::to_vec(&auth)?)?;
    Ok(auth)
}
fn read_line(s: &mut impl Read) -> Result<Value> {
    let mut buf = [0u8; 16384];
    let mut len = 0;
    while len < buf.len() {
        let n = s.read(&mut buf[len..])?;
        ensure!(n > 0);
        len += n;
        if buf[..len].contains(&b'\n') {
            let v: Value = serde_json::from_slice(&buf[..len])?;
            ensure!(v.is_object());
            return Ok(v);
        }
    }
    bail!("Message too large")
}
fn send(s: &mut impl Write, v: &Value) -> Result<()> {
    let mut b = serde_json::to_vec(v)?;
    b.push(b'\n');
    s.write_all(&b)?;
    s.flush()?;
    Ok(())
}
fn timeout(s: &TcpStream) -> Result<()> {
    s.set_read_timeout(Some(Duration::from_secs(5)))?;
    s.set_write_timeout(Some(Duration::from_secs(5)))?;
    Ok(())
}
pub fn serve(
    dir: &Path,
    auth: Value,
    port: u16,
    handler: impl Fn(Value) -> Result<Value> + Send + 'static,
) -> Result<u16> {
    let pem = fs::read(dir.join("device.pem"))?;
    let certs = rustls_pemfile::certs(&mut pem.as_slice()).collect::<std::io::Result<Vec<_>>>()?;
    ensure!(fingerprint(certs.first().context("cert")?) == txt(&auth, "code"));
    let key = rustls_pemfile::private_key(&mut pem.as_slice())?.context("key")?;
    let config = Arc::new(
        rustls::ServerConfig::builder_with_provider(
            crypto::CryptoProvider::get_default().unwrap().clone(),
        )
        .with_safe_default_protocol_versions()?
        .with_no_client_auth()
        .with_single_cert(certs, key)?,
    );
    let listener = TcpListener::bind(("0.0.0.0", port))?;
    let bound = listener.local_addr()?.port();
    if port != 0 {
        let answer = format!("{}{}", PREFIX, txt(&auth, "code"));
        if let Ok(sock) = UdpSocket::bind(("0.0.0.0", port)) {
            thread::spawn(move || {
                let mut b = [0u8; 256];
                while let Ok((n, a)) = sock.recv_from(&mut b) {
                    if &b[..n] == QUERY && a.ip().to_string().parse().is_ok_and(local) {
                        let _ = sock.send_to(answer.as_bytes(), a);
                    }
                }
            });
        }
    }
    thread::spawn(move || {
        let mut retry = Instant::now();
        for stream in listener.incoming().flatten() {
            let _ = (|| -> Result<()> {
                ensure!(stream
                    .peer_addr()?
                    .ip()
                    .to_string()
                    .parse()
                    .is_ok_and(local));
                timeout(&stream)?;
                let mut conn = rustls::StreamOwned::new(
                    rustls::ServerConnection::new(config.clone())?,
                    stream,
                );
                let req = read_line(&mut conn)?;
                if Instant::now() < retry {
                    return send(&mut conn, &json!({"error":"Please retry shortly"}));
                }
                if !authorize(&auth, txt(&req, "password")) {
                    retry = Instant::now() + Duration::from_secs(3);
                    return send(
                        &mut conn,
                        &json!({"error":"Şifre yanlış / Incorrect password"}),
                    );
                }
                let reply = handler(req).unwrap_or_else(|_| json!({"error":"Invalid command"}));
                send(&mut conn, &reply)
            })();
        }
    });
    Ok(bound)
}
// The paired fingerprint is the trust anchor. Rustls still checks the handshake signature.
#[derive(Debug)]
struct Paired(String);
fn algs() -> crypto::WebPkiSupportedAlgorithms {
    crypto::CryptoProvider::get_default()
        .unwrap()
        .signature_verification_algorithms
}
impl ServerCertVerifier for Paired {
    fn verify_server_cert(
        &self,
        cert: &CertificateDer<'_>,
        _: &[CertificateDer<'_>],
        _: &ServerName<'_>,
        _: &[u8],
        _: UnixTime,
    ) -> std::result::Result<ServerCertVerified, Error> {
        if fingerprint(cert) == self.0 {
            Ok(ServerCertVerified::assertion())
        } else {
            Err(Error::General("Device code mismatch".into()))
        }
    }
    fn verify_tls12_signature(
        &self,
        msg: &[u8],
        cert: &CertificateDer<'_>,
        sig: &DigitallySignedStruct,
    ) -> std::result::Result<HandshakeSignatureValid, Error> {
        crypto::verify_tls12_signature(msg, cert, sig, &algs())
    }
    fn verify_tls13_signature(
        &self,
        msg: &[u8],
        cert: &CertificateDer<'_>,
        sig: &DigitallySignedStruct,
    ) -> std::result::Result<HandshakeSignatureValid, Error> {
        crypto::verify_tls13_signature(msg, cert, sig, &algs())
    }
    fn supported_verify_schemes(&self) -> Vec<SignatureScheme> {
        algs().supported_schemes()
    }
}
#[derive(Clone, Default)]
pub struct Login {
    pub ip: String,
    pub code: String,
    pub password: String,
}
impl Login {
    pub fn request(&self, op: &str, minutes: u32, reply: &str, port: u16) -> Result<Value> {
        ensure!(valid(&self.ip, &self.code), "IP / code");
        let stream = TcpStream::connect_timeout(
            &(self.ip.parse::<Ipv4Addr>()?, port).into(),
            Duration::from_secs(4),
        )?;
        timeout(&stream)?;
        let cfg = rustls::ClientConfig::builder_with_provider(
            crypto::CryptoProvider::get_default().unwrap().clone(),
        )
        .with_safe_default_protocol_versions()?
        .dangerous()
        .with_custom_certificate_verifier(Arc::new(Paired(self.code.clone())))
        .with_no_client_auth();
        let mut conn = rustls::StreamOwned::new(
            rustls::ClientConnection::new(Arc::new(cfg), "localhost".try_into()?)?,
            stream,
        );
        send(
            &mut conn,
            &json!({"action":op,"password":self.password,"minutes":minutes,"reply":reply}),
        )?;
        let v = read_line(&mut conn)?;
        if let Some(e) = v["error"].as_str() {
            bail!("{}", e)
        }
        ensure!(v["remaining"].is_number() && v["game"]["remaining"].is_number());
        Ok(v)
    }
}
