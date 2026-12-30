## What's new in Windows 3.0.4

- **Minecraft Java stays on gaming time.** After recognizing the game, PC Guardian follows the same Java process through title changes and full-screen transitions until it exits. Opening CurseForge alone does not count as playing.
- **Daily limits recover on startup.** Missing or zero base limits fall back to 180 minutes for everyday use and 120 for gaming. Valid custom limits remain in place. Restarting on the same day does not refill spent time.
- **Automatic app restart.** From 3.0.4 onward, a successful update check that finds a newer signed package restarts PC Guardian after verification. The new version confirms the update on first display. Windows and games stay open. The panel may require sign-in again if automatic login is off.

### Upgrade on each PC

In 3.0.3, open **Updates**, check for updates and choose **Restart** once 3.0.4 is ready. On 2.x, exit from the tray and reopen after downloading. If you tested the earlier local 3.0.4 preview, replace it manually with this release because the version numbers match.

For manual installation, extract the entire ZIP into a permanent folder. Exit older copies first. Run **PC Guardian.exe** on the tracked PC and **Yonetici.exe** on the administrator PC. Keep WebView2Loader.dll and the _internal folder alongside both executables. Existing pairing and usage records stay in the Windows account.
