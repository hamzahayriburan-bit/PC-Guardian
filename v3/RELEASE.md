## What's new in Windows 3.0.3

**Minecraft Java Edition on CurseForge now uses the gaming budget.** When PC Guardian detects the game window, everyday time pauses. Close the game to resume everyday tracking. Opening CurseForge alone does not start the gaming timer.

The detector checks the Java executable, window class and title. It also recognizes supported Minecraft runtime paths when a modpack replaces the window title. A custom Java path combined with a renamed window can still prevent detection. The automatic close list stays unchanged to protect unrelated Java applications.

**Update the tracked PC first.** The mobile app and administrator panel do not need an update for this fix. To verify it, launch a modpack and check that **Minecraft Java** appears and only gaming time decreases.

### Upgrade on each PC

On 3.x, open **Updates** and check for updates. Once **3.0.3** is ready, choose **Restart**. On 2.x, exit completely from the system tray and reopen the program after the download. The X button hides the window. If you already run the local 3.0.3 build, no download is needed.

For manual installation, extract the entire ZIP into a permanent folder. Exit older copies first. Run **PC Guardian.exe** on the tracked PC and **Yonetici.exe** on the administrator PC. Keep WebView2Loader.dll and the _internal folder alongside both executables. Existing pairing and usage records stay in the Windows account.
