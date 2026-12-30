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
