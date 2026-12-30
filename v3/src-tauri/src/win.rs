use crate::*;
use std::{
    collections::HashMap,
    mem::size_of,
    ptr::{null, null_mut},
};
use windows_sys::Win32::{
    Foundation::*,
    Security::Credentials::*,
    System::{
        Diagnostics::ToolHelp::*, RemoteDesktop::*, SystemInformation::GetTickCount64, Threading::*,
    },
    UI::{Input::KeyboardAndMouse::*, WindowsAndMessaging::*},
};
use winreg::{enums::*, RegKey};
fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain([0]).collect()
}
fn decode(w: &[u16]) -> String {
    String::from_utf16_lossy(&w[..w.iter().position(|x| *x == 0).unwrap_or(w.len())])
}
pub fn confirm(s: &str) -> bool {
    unsafe {
        MessageBoxW(
            null_mut(),
            wide(s).as_ptr(),
            wide("PC Guardian").as_ptr(),
            MB_YESNO | MB_DEFBUTTON2 | MB_TOPMOST,
        ) == IDYES
    }
}
pub fn alert(s: &str) {
    unsafe {
        MessageBoxW(
            null_mut(),
            wide(s).as_ptr(),
            wide("PC Guardian").as_ptr(),
            MB_OK | MB_TOPMOST,
        );
    }
}
pub fn beep() {
    unsafe {
        windows_sys::Win32::System::Diagnostics::Debug::MessageBeep(MB_ICONINFORMATION);
    }
}
pub fn lock() {
    unsafe {
        windows_sys::Win32::System::Shutdown::LockWorkStation();
    }
}
pub fn locked() -> bool {
    unsafe {
        let (mut ptr, mut len) = (null_mut(), 0);
        if WTSQuerySessionInformationW(null_mut(), u32::MAX, WTSSessionInfoEx, &mut ptr, &mut len)
            == 0
        {
            return false;
        }
        let p = ptr as *const u32;
        let locked = len >= 20 && *p == 1 && (*p.add(3) != 0 || *p.add(4) == 0);
        WTSFreeMemory(ptr.cast());
        locked
    }
}
pub struct Input {
    pos: POINT,
    moved: Option<Instant>,
}
impl Input {
    pub fn new() -> Self {
        let mut pos = POINT::default();
        unsafe {
            GetCursorPos(&mut pos);
        }
        Self { pos, moved: None }
    }
    pub fn active(&mut self) -> bool {
        unsafe {
            let mut p = POINT::default();
            if GetCursorPos(&mut p) != 0 && (p.x != self.pos.x || p.y != self.pos.y) {
                self.moved = Some(Instant::now());
                self.pos = p;
            }
            let mut info = LASTINPUTINFO {
                cbSize: size_of::<LASTINPUTINFO>() as u32,
                dwTime: 0,
            };
            (GetLastInputInfo(&mut info) != 0
                && (GetTickCount64() as u32).wrapping_sub(info.dwTime) < 300000)
                || self.moved.is_some_and(|t| t.elapsed().as_secs() < 300)
        }
    }
}
pub struct Guard(HANDLE);
impl Drop for Guard {
    fn drop(&mut self) {
        unsafe {
            CloseHandle(self.0);
        }
    }
}
pub fn instance(admin: bool, auto: bool) -> Result<Option<(Guard, Guard)>> {
    unsafe {
        let name = if admin {
            r"Local\PCGuardian.Admin"
        } else {
            r"Local\PCGuardian.Desktop"
        };
        let event = CreateEventW(null(), 0, 0, wide(&format!("{name}.Show")).as_ptr());
        ensure!(!event.is_null());
        let wake = Guard(event);
        let m = CreateMutexW(null(), 0, wide(name).as_ptr());
        let exists = GetLastError() == ERROR_ALREADY_EXISTS;
        ensure!(!m.is_null());
        let mutex = Guard(m);
        if exists {
            if !auto {
                SetEvent(event);
            }
            return Ok(None);
        }
        Ok(Some((mutex, wake)))
    }
}
impl Guard {
    pub fn id(&self) -> usize {
        self.0 as usize
    }
}
pub fn wake(event: usize) -> bool {
    unsafe { WaitForSingleObject(event as HANDLE, 0) == WAIT_OBJECT_0 }
}
unsafe extern "system" fn collect(h: HWND, param: LPARAM) -> i32 {
    unsafe {
        if IsWindowVisible(h) != 0 {
            let mut pid = 0;
            GetWindowThreadProcessId(h, &mut pid);
            let v = &mut *(param as *mut Vec<(u32, usize)>);
            v.push((pid, h as usize));
        }
        1
    }
}
fn windows() -> Vec<(u32, usize)> {
    let mut w = Vec::new();
    unsafe {
        EnumWindows(Some(collect), &mut w as *mut _ as _);
    }
    w
}
fn path(pid: u32) -> Option<String> {
    unsafe {
        let h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid);
        if h.is_null() {
            return None;
        }
        let _p = Guard(h);
        let mut buf = [0u16; 1024];
        let mut n = 1024;
        (QueryFullProcessImageNameW(h, 0, buf.as_mut_ptr(), &mut n) != 0).then(|| decode(&buf))
    }
}
fn library(s: &str) -> Option<String> {
    let parts: Vec<_> = s.split(['\\', '/']).collect();
    let exe = parts.last()?.to_lowercase();
    if [
        "launcher",
        "helper",
        "crash",
        "setup",
        "updater",
        "installer",
        "reporter",
        "overlay",
        "anticheat",
    ]
    .iter()
    .any(|p| exe.contains(p))
    {
        return None;
    }
    for w in parts.windows(4) {
        if w[0].eq_ignore_ascii_case("steamapps")
            && w[1].eq_ignore_ascii_case("common")
            && !["steamworks shared", "steamvr", "wallpaper_engine"]
                .contains(&w[2].to_lowercase().as_str())
        {
            return Some(w[2].into());
        }
        if w[0].eq_ignore_ascii_case("xboxgames") && w[2].eq_ignore_ascii_case("content") {
            return Some(w[1].into());
        }
    }
    None
}

fn java(exe: &str) -> bool {
    matches!(
        exe.rsplit(['\\', '/'])
            .next()
            .unwrap_or("")
            .to_ascii_lowercase()
            .as_str(),
        "javaw.exe" | "java.exe"
    )
}

fn minecraft_runtime(file: &str) -> bool {
    let lower = file.replace('/', "\\").to_ascii_lowercase();
    lower.contains("\\curseforge\\minecraft\\")
        || lower.contains("\\.minecraft\\")
        || lower.contains("\\minecraft launcher\\runtime\\")
        || lower.contains("\\minecraft\\install\\runtime\\")
}

pub(crate) fn minecraft_window(exe: &str, title: &str, class: &str) -> bool {
    if !java(exe) {
        return false;
    }
    let label = title.trim().to_ascii_lowercase();
    if label.contains("launcher") || label.contains("server") && class == "SunAwtFrame" {
        return false;
    }
    let named = label
        .split(|c: char| c.is_ascii_whitespace() || "*-:[]()".contains(c))
        .any(|s| s == "minecraft");
    match class {
        "GLFW30" | "LWJGL" => named || minecraft_runtime(exe),
        "SunAwtFrame" => {
            label == "minecraft"
                || label
                    .strip_prefix("minecraft ")
                    .is_some_and(|s| s.starts_with("1."))
        }
        _ => false,
    }
}

fn minecraft(exe: &str, hwnd: HWND) -> bool {
    if !java(exe) {
        return false;
    }
    unsafe {
        let mut title = [0u16; 512];
        let mut class = [0u16; 128];
        GetClassNameW(hwnd, class.as_mut_ptr(), class.len() as i32);
        GetWindowTextW(hwnd, title.as_mut_ptr(), title.len() as i32);
        minecraft_window(exe, &decode(&title), &decode(&class))
    }
}

pub struct Detector {
    pub source: &'static str,
    cached: Option<(Guard, String, &'static str)>,
    names: HashMap<String, String>,
    sent: HashMap<u32, usize>,
}
impl Detector {
    #[cfg(test)]
    pub fn fixture() -> Self {
        // Unrelated games may be running on the developer PC.
        let mut d = Self::new();
        d.names.clear();
        d
    }
    pub fn new() -> Self {
        let cfg: Value = serde_json::from_str(include_str!("../config.json")).unwrap();
        Self {
            names: cfg["games"]
                .as_object()
                .unwrap()
                .iter()
                .map(|(k, v)| (k.to_lowercase(), v.as_str().unwrap().into()))
                .collect(),
            sent: HashMap::new(),
            cached: None,
            source: "idle",
        }
    }
    pub fn detect(&mut self, manual: &[String]) -> Option<String> {
        self.source = "idle";
        unsafe {
            // A process handle remains tied to this JVM even if Windows reuses its PID.
            if let Some((process, title, source)) = &self.cached {
                if (*source != "manual" || manual.contains(title))
                    && WaitForSingleObject(process.0, 0) == WAIT_TIMEOUT
                {
                    self.source = *source;
                    return Some(title.clone());
                }
                self.cached = None;
            }
            let h = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
            if h != INVALID_HANDLE_VALUE {
                let _guard = Guard(h);
                let mut p = PROCESSENTRY32W::default();
                p.dwSize = size_of::<PROCESSENTRY32W>() as u32;
                let mut ok = Process32FirstW(h, &mut p);
                while ok != 0 {
                    let file = decode(&p.szExeFile).to_lowercase();
                    if let Some(title) = self
                        .names
                        .get(&file)
                        .or_else(|| manual.iter().find(|x| **x == file))
                    {
                        self.source = if self.names.contains_key(&file) {
                            "known"
                        } else {
                            "manual"
                        };
                        let handle = OpenProcess(0x00100000, 0, p.th32ProcessID);
                        if !handle.is_null() {
                            let guard = Guard(handle);
                            if path(p.th32ProcessID).is_some_and(|path| {
                                path.rsplit('\\')
                                    .next()
                                    .is_some_and(|base| base.to_lowercase() == file)
                            }) {
                                self.cached = Some((guard, title.clone(), self.source));
                            }
                        }
                        return Some(title.clone());
                    }
                    ok = Process32NextW(h, &mut p);
                }
            }
            let mut wins = windows();
            wins.sort_unstable();
            let mut last = None;
            for (pid, handle) in wins {
                if last.as_ref().map(|(id, _)| *id) != Some(pid) {
                    last = Some((pid, path(pid)));
                }
                let Some((_, Some(exe))) = &last else {
                    continue;
                };
                if minecraft(exe, handle as HWND) {
                    let h = OpenProcess(0x00100000 /* SYNCHRONIZE */, 0, pid);
                    if !h.is_null() {
                        let process = Guard(h);
                        let mut owner = 0;
                        GetWindowThreadProcessId(handle as HWND, &mut owner);
                        if owner == pid && WaitForSingleObject(h, 0) == WAIT_TIMEOUT {
                            self.cached = Some((process, "Minecraft Java".into(), "minecraft"));
                        }
                    }
                    self.source = "minecraft";
                    return Some("Minecraft Java".into());
                }
                if GetWindowTextLengthW(handle as HWND) > 0 && !java(exe) {
                    if let Some(name) = library(exe) {
                        self.source = "library";
                        return Some(name);
                    }
                }
            }
            None
        }
    }
    pub fn close_supported(&mut self, expired: bool) {
        if !expired {
            self.sent.clear();
            return;
        }
        let wins: Vec<_> = windows()
            .into_iter()
            .filter(|(_, h)| unsafe { GetWindowTextLengthW(*h as HWND) > 0 })
            .collect();
        self.sent.retain(|p, h| wins.contains(&(*p, *h)));
        for (pid, handle) in wins {
            unsafe {
                if self.sent.contains_key(&pid) {
                    continue;
                }
                let hwnd = handle as HWND;
                if !GetWindow(hwnd, GW_OWNER).is_null() {
                    continue;
                }
                let Some(exe) = path(pid) else { continue };
                let name = exe.rsplit('\\').next().unwrap_or("").to_lowercase();
                if !self.names.contains_key(&name) || name == "windows10universal.exe" {
                    continue;
                }
                let mut current = 0;
                GetWindowThreadProcessId(hwnd, &mut current);
                if current == pid && PostMessageW(hwnd, WM_CLOSE, 0, 0) != 0 {
                    self.sent.insert(pid, handle);
                }
            }
        }
    }
}
const TARGET: &str = "PCGuardian/Panel/AutomaticLogin";
const RUN: &str = r"Software\Microsoft\Windows\CurrentVersion\Run";
fn entry(admin: bool) -> &'static str {
    if admin {
        "PCGuardianAdmin"
    } else {
        "PCGuardian"
    }
}
pub fn enabled(admin: bool) -> bool {
    RegKey::predef(HKEY_CURRENT_USER)
        .open_subkey(RUN)
        .and_then(|k| k.get_value::<String, _>(entry(admin)))
        .is_ok_and(|s| s.contains(update::exe(admin)))
}
pub fn startup(admin: bool, on: bool, code: &str, password: &str) -> Result<()> {
    let (k, _) = RegKey::predef(HKEY_CURRENT_USER).create_subkey(RUN)?;
    if !on {
        if let Err(e) = k.delete_value(entry(admin)) {
            if e.kind() != std::io::ErrorKind::NotFound {
                return Err(e.into());
            }
        }
        if admin {
            unsafe {
                if CredDeleteW(wide(TARGET).as_ptr(), CRED_TYPE_GENERIC, 0) == 0
                    && GetLastError() != ERROR_NOT_FOUND
                {
                    bail!("Credential Manager")
                }
            }
        }
        return Ok(());
    }
    let exe = update::install(admin)?;
    let cmd = format!(
        "\"{}\"{}",
        exe.display(),
        if admin { " --admin --auto-panel" } else { "" }
    );
    ensure!(cmd.encode_utf16().count() < 260);
    if admin {
        let (mut target, mut user, mut pw) = (
            wide(TARGET),
            wide(code),
            password.encode_utf16().collect::<Vec<_>>(),
        );
        let mut c = CREDENTIALW::default();
        c.Type = CRED_TYPE_GENERIC;
        c.Persist = CRED_PERSIST_LOCAL_MACHINE;
        c.TargetName = target.as_mut_ptr();
        c.UserName = user.as_mut_ptr();
        c.CredentialBlob = pw.as_mut_ptr().cast();
        c.CredentialBlobSize = (pw.len() * 2) as u32;
        ensure!(unsafe { CredWriteW(&c, 0) } != 0, "Credential Manager");
    }
    k.set_value(entry(admin), &cmd)?;
    ensure!(enabled(admin));
    Ok(())
}
pub fn restore() -> Option<(String, String)> {
    unsafe {
        let mut c = null_mut();
        if CredReadW(wide(TARGET).as_ptr(), CRED_TYPE_GENERIC, 0, &mut c) == 0 {
            return None;
        }
        let x = &*c;
        let mut n = 0;
        if !x.UserName.is_null() {
            while n < 32 && *x.UserName.add(n) != 0 {
                n += 1
            }
        }
        let ret = if n == 32 && !x.CredentialBlob.is_null() {
            let code = decode(std::slice::from_raw_parts(x.UserName, n));
            let bytes = std::slice::from_raw_parts(x.CredentialBlob, x.CredentialBlobSize as usize);
            let pw = decode(
                &bytes
                    .chunks_exact(2)
                    .map(|b| u16::from_le_bytes([b[0], b[1]]))
                    .collect::<Vec<_>>(),
            );
            Some((code, pw))
        } else {
            None
        };
        CredFree(c.cast());
        ret
    }
}
