## What's new in Windows 3.1.0

Update both Windows apps, connect to the tracked PC and open **Tools / Araçlar** in the administrator panel.

- **Weekly schedules and bedtime.** Set separate everyday and gaming limits for each weekday. Both features are optional. The tracked PC uses its local clock and keeps the rules when the panel disconnects.
- **Time resets and rewards.** Select a budget and choose **Reset time** to refill today's allowance or set the remaining balance to zero. Refilling clears today's adjustments and pending request for that budget. Recorded history stays intact. **Reward** adds 10, 15, 30 or 60 gaming minutes for today.
- **Game detection and reports.** Add executable names for tracking, check how the current game was recognized and see the last daily reset. Charts cover today and the last 7 or 30 days. Per-game records start with 3.1.0.
- **Desktop alerts.** Opt in to game start and end notifications and warnings at 15 and 5 minutes remaining. The Windows panel must be connected.
- **Appearance and update history.** Choose a theme, snow density, 60 or 30 FPS target, or reduced motion. Open **Changes** to review recent versions.
- **Update restarts.** Starting with this build, restarting into a verified newer release no longer asks for the client administrator password. Exit and protected settings still require it when configured.

Bedtime does not block Windows sign-in. After a five-minute grace period, PC Guardian requests a normal close for supported games. Manual entries and Minecraft Java receive warnings only.

### Upgrade on each PC

On 3.0.4, open **Updates** and check now, or let automatic updates check at launch and every six hours. If an older build asks for a password, its existing rules still apply during this upgrade. If you installed a local 3.1.0 preview, replace it manually because the updater skips matching versions.

For manual installation, extract the entire ZIP into a permanent folder. Exit older copies first. Run **PC Guardian.exe** on the tracked PC and **Yonetici.exe** on the administrator PC. Keep WebView2Loader.dll and the _internal folder alongside both executables. Existing pairing and usage records stay in the Windows account.
