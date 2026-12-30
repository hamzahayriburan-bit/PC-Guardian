# PC Guardian

[![Latest release](https://img.shields.io/github/v/release/hamzahayriburan-bit/PC-Guardian?color=249c77)](https://github.com/hamzahayriburan-bit/PC-Guardian/releases/latest)
![Rust and Tauri](https://img.shields.io/badge/Rust-Tauri_2-3776AB)
![Windows 10 and 11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4)
![Languages](https://img.shields.io/badge/Languages-TR%20%7C%20EN-7756BF)
[![MIT license](https://img.shields.io/badge/License-MIT-249c77)](LICENSE)

**[Download for Windows](https://github.com/hamzahayriburan-bit/PC-Guardian/releases/latest)** · [Setup guide](docs/SETUP.md) · [Release history](https://github.com/hamzahayriburan-bit/PC-Guardian/releases)

**Two daily time budgets, one Windows desktop.** PC Guardian tracks everyday computer use and gaming separately. A second Windows PC or a paired phone can review time requests, adjust limits and see recent usage. The interface supports Turkish and English.

![PC Guardian showing 2 hours 8 minutes of normal use left while a game is running](docs/screenshots/client.png)

## Mobile 0.4.0

**[Android APK](https://github.com/hamzahayriburan-bit/PC-Guardian/releases/download/mobile-v0.4.0/PCGuardian-Mobile-0.4.0.apk)** · **[SideStore source](https://raw.githubusercontent.com/hamzahayriburan-bit/PC-Guardian/updates/mobile/source.json)** · [Unsigned IPA and checksums](https://github.com/hamzahayriburan-bit/PC-Guardian/releases/tag/mobile-v0.4.0)

Install 0.4.0 manually once. Tap the update icon to see release notes, check immediately or manage automatic checks. The app checks GitHub at launch and every six hours while active. On Android, follow download progress and confirm the verified package in the system installer. On iPhone, copy the source link into SideStore, then sign and install there.

For setup and permissions see the [mobile guide](mobile/README.md). Windows and mobile updates use separate version feeds.

## What's new in Windows 3.2.0

Open **Tools / Araçlar** in the connected administrator panel. Break reminders, phone game alerts and clock monitoring are off by default.

- **Break reminders.** Enable **Schedule → Break reminders** to suggest a five-minute break after 60 active minutes. The reminder leaves games and apps open.
- **Game alerts on phones.** Enable game alerts under **Alerts** to send the detected game name to registered phones through Firebase. This requires a configured Windows sender and mobile notifications.
- **Clock changes.** When enabled, the running client alerts the panel and registered phones if local time shifts by at least two minutes relative to system uptime. Time zone changes and automatic corrections can also trigger alerts.
- **Device details.** Check **Diagnostics** for the client version, connection status, address, last contact and latest detected clock change.
- **Settings backup.** Save limits, schedules, game names and alert preferences as JSON. Review the settings before restoring. Backups exclude passwords, pairing codes, notification keys and usage history.
- **Appearance and performance.** Try the amber and high-contrast themes and animated charts. The detector now follows recognized game processes without scanning the full process list every half second.

The [mobile companion](https://github.com/hamzahayriburan-bit/PC-Guardian/tree/main/mobile) adds schedules, reports, rewards, resets and backup controls in 0.3.0. Install phone updates separately. This release contains the Windows ZIP only.

### Upgrade on each PC

In 3.1.0, open **Updates / Güncellemeler** and check now. With automatic updates enabled, PC Guardian checks at launch and every six hours. Each app restarts after verifying the package. A local preview with the same version number will skip the download.

For manual installation, extract the entire ZIP into a permanent folder. Exit older copies first. Run **PC Guardian.exe** on the tracked PC and **Yonetici.exe** on the administrator PC. Keep WebView2Loader.dll and the _internal folder alongside both executables. Existing pairing and usage records stay in the Windows account.

[Mobile companion for Android and iOS](mobile/README.md) · [Windows setup and notification privacy](docs/SETUP.md)

## Changes in Windows 3.1.0

Update both Windows apps, connect to the tracked PC and open **Tools / Araçlar** in the administrator panel.

- **Weekly schedules and bedtime.** Set separate everyday and gaming limits for each weekday. Both features are optional. The tracked PC uses its local clock and keeps the rules when the panel disconnects.
- **Time resets and rewards.** Select a budget and choose **Reset time** to refill today's allowance or set the remaining balance to zero. Refilling clears today's adjustments and pending request for that budget. Recorded history stays intact. **Reward** adds 10, 15, 30 or 60 gaming minutes for today.
- **Game detection and reports.** Add executable names for tracking, check how the current game was recognized and see the last daily reset. Charts cover today and the last 7 or 30 days. Per-game records start with 3.1.0.
- **Desktop alerts.** Opt in to game start and end notifications and warnings at 15 and 5 minutes remaining. The Windows panel must be connected.
- **Appearance and update history.** Choose a theme, snow density, 60 or 30 FPS target, or reduced motion. Open **Changes** to review recent versions.
- **Update restarts.** Starting with this build, restarting into a verified newer release no longer asks for the client administrator password. Exit and protected settings still require it when configured.

Bedtime does not block Windows sign-in. After a five-minute grace period, PC Guardian requests a normal close for supported games. Manual entries and Minecraft Java receive warnings only.

## Changes in Windows 3.0.4

- **Minecraft Java stays on gaming time.** After recognizing the game, PC Guardian follows the same Java process through title changes and full-screen transitions until it exits. Opening CurseForge alone does not count as playing.
- **Daily limits recover on startup.** Missing or zero base limits fall back to 180 minutes for everyday use and 120 for gaming. Valid custom limits remain in place. Restarting on the same day does not refill spent time.
- **Automatic app restart.** From 3.0.4 onward, a successful update check that finds a newer signed package restarts PC Guardian after verification. The new version confirms the update on first display. Windows and games stay open. The panel may require sign-in again if automatic login is off.

## Changes in Windows 3.0.2

- **Check the version before signing in.** The connection card shows the running version. Both Windows dashboards and the Updates dialog read it from the executable.
- **Smoother animations.** Both dashboards synchronize snowfall with screen refresh and target 60 animation updates per second. Effects pause in the system tray.
- **Manage time away from home.** This release includes Tailscale support from the 3.0.1 preview. Use the tracked PC's Tailscale IPv4 address over mobile data. Keep TCP 47836 private.
- **Optional phone alerts.** Registered phones can receive time requests and decisions through Firebase Cloud Messaging. Only the first valid response changes the budget. Setup requires a sender key on the tracked PC and a configured mobile app. iOS also requires APNs and a push-enabled signing profile.

## Changes in 3.0.0

- Both Windows applications now use Rust and Tauri 2 with a local WebView2 interface. The Python implementation remains in `client/` for reference.
- Snow uses small moving layers. The administrator panel schedules motion with the display refresh cycle and targets 60 updates per second. Effects stop in the tray while tracking and notifications continue.
- The Windows app restarts after verifying a new update. Pairing, history and time budgets carry over from 2.x.

## Changes in 2.0.1

- **Lower background CPU use.** Minimizing or hiding the panel stops its effect loop and hides the WebView surface. Timers, remote requests and notifications continue.
- **Gaming priority.** The client pauses continuous animation during games and while Windows is locked. With the dashboard open, snow runs at about 12 frames per second. Click effects run briefly on demand.
- **Faster game checks.** The client reads one Windows process snapshot per check and keeps the existing detector as a fallback. The detection interval remains half a second.

## Changes in 2.0.0

- The Windows app now renders the two Google Stitch designs with local HTML, CSS and JavaScript. Snow, click sparkles and animated dials run in WebView2. Toggle the snowflake to stop snowfall.
- The new sign-in screen supports local discovery, saved devices and manual pairing. Usage history combines daily totals and connection events.
- Choose everyday or gaming time in the request window, select a preset or enter up to 1,440 minutes, and add a short note. The administrator can answer from the dashboard or the tray notification.
- The Windows builds include local fonts and styles. Use 64-bit Windows with Microsoft Edge WebView2 Runtime installed. The native interface remains available as a fallback if WebView2 cannot load.

![Administrator sign-in screen](docs/screenshots/login.png)

## Changes in 1.8.1

- **One window per role.** Opening the client or administrator panel again restores its existing window, even from the tray. Each Windows session can run one client and one panel together. Exit older versions once when upgrading.

## Changes in 1.8.0

- **English and Turkish.** Select EN or TR on each PC and restart the application from the tray. Personal messages stay in their original language.
- **Optional automatic updates.** Choose **Güncellemeler / Updates** on each PC. The Windows apps check GitHub at launch and every six hours. Each new package must pass the signed manifest, SHA-256 and application checks. PC Guardian restarts automatically and displays the installed version.
- **Panel startup fix.** The panel saves Unicode passwords in Windows Credential Manager and verifies the login entry. Enabling startup copies the application to a stable per-user location.
- **Dashboard refresh.** The active timer has a gently pulsing outline. The selected budget appears above the administrator controls, with separate colors for play and everyday use.

## Changes in 1.7.0

- **Two live dials.** Teal shows everyday time and violet shows gaming time. Each dial displays the remaining time, percentage and today's adjusted allowance. The active card has a brighter outline. The dials animate on launch and when an allowance changes.
- **One-day deductions.** In the administrator panel, select a category, enter a positive number of minutes and choose **− Bugünden düş**. A deduction cannot take the balance below zero or inflate recorded usage.
- **A clearer daily reset.** The client checks its own local date at startup, while running and before processing remote commands. It writes the new day's record even if nobody has started using the computer. Both bonuses and deductions expire at midnight. The panel shows the client's date.
- **Redesigned controls.** An animated balance bar and pending requests sit beside the adjustment controls. Today's changes and the recurring daily limit have separate controls.

![Administrator panel with the date, 15-minute deduction, pending request and daily limit controls](docs/screenshots/admin.png)

The screenshots show the application running with sample data.

**Example** — With 90 minutes remaining, deducting 30 leaves 60. Adding 15 brings the balance to 75. Tomorrow starts at the configured daily limit. If a deduction exhausts today's time, the usual expiration behavior applies.

## Why I built it

I wanted to answer a practical question at home. If a game is open, how much time is left for everything else? A single screen timer could not answer that. I chose separate budgets and added a way to ask for a few more minutes to finish a match without leaving the game to find an administrator.

## How it works

| Situation | Everyday use | Gaming |
| --- | --- | --- |
| Active, no game detected | Counts down | Paused |
| Active, a game is open | Paused | Counts down |
| Idle for five minutes or Windows locked | Paused | Paused |
| Local midnight | Resets to 180 min by default | Resets to 120 min by default |

A detected game counts even when minimized. Daily limits persist, while bonus minutes and deductions expire at midnight. The client warns at 15 and 5 minutes remaining.

### A request from start to finish

1. The user chooses **Ek süre iste**, selects a category and enters a duration and optional reason.
2. The administrator receives a desktop notification, even with the panel in the system tray. They can accept or decline and write a reply.
3. The client checks the request ID, saves the result and displays the decision. If the same approval arrives twice, only the first one adds minutes.

## Run locally

Use Windows x64, WebView2 Runtime, stable Rust with the MSVC toolchain, Visual Studio C++ Build Tools and the Windows SDK. The frontend is included. From PowerShell at the repository root run

```powershell
.\v3\Build.ps1
```

The script tests both roles and builds the portable ZIP in `v3/`. See the [Windows setup guide](docs/SETUP.md) for pairing.

## Scope and limitations

- Use only on devices you manage, with the knowledge of the people using them. Remote management stays off until configured.
- When everyday time expires, the app requests a Windows lock once. The user can sign in again. Closing the application stops tracking.
- When gaming time expires during a game, a five-minute grace period gives the player time to save. The app then requests a normal window close for supported games. A game can refuse or ask for confirmation. Progress is never saved automatically.
- Process names and installation folders are imperfect signals. A background game can keep everyday time paused. Usage reports track recorded budget consumption and exclude time beyond an exhausted budget.
- The Windows panel must be connected for desktop alerts. Optional mobile alerts are sent by the tracked PC independently. An interruption alone cannot identify its cause.

[Architecture and data handling](docs/ARCHITECTURE.md) · [Installation and testing](docs/SETUP.md)

## Development and AI disclosure

I created the 2.0 dashboard designs with Google Stitch and used Codex to integrate them into the application. I defined the requirements, chose the workflows, tested the application on Windows and reported issues, including missed Roblox detection and idle recovery. I used **OpenAI Codex** to generate the implementation, automated tests, packaging scripts and documentation. I directed the iterations and evaluated the results. This is an AI-assisted learning project, and I am still building my understanding of the code.

One example of that process was the game detector. My first tests showed that a short list of executable names missed Roblox. The revised detector recognizes additional names and uses visible game windows in Steam and Xbox installation folders as a fallback. The automatic close feature uses a narrower list because guessing wrong there could interrupt unrelated work.

## License

PC Guardian is available under the [MIT License](LICENSE). Bundled fonts and Material Symbols retain their [upstream licenses](v3/ui/fonts).
