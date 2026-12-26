## What's new in Windows 3.0.2

- **Check the version before signing in.** The connection card shows the running version. Both Windows dashboards and the Updates dialog read it from the executable.
- **Smoother animations.** Both dashboards synchronize snowfall with screen refresh and target 60 animation updates per second. Effects pause in the system tray.
- **Manage time away from home.** This release includes Tailscale support from the 3.0.1 preview. Use the tracked PC's Tailscale IPv4 address over mobile data. Keep TCP 47836 private.
- **Optional phone alerts.** Registered phones can receive time requests and decisions through Firebase Cloud Messaging. Only the first valid response changes the budget. Setup requires a sender key on the tracked PC and a configured mobile app. iOS also requires APNs and a push-enabled signing profile.

### Upgrade on each PC

On 3.x, open **Updates** and check for updates. Once **3.0.2** is ready, choose **Restart**. On 2.x, exit completely from the system tray and reopen the program after the download. The X button hides the window. If you already run the local 3.0.2 build, no download is needed.

For manual installation, extract the entire ZIP into a permanent folder. Exit older copies first. Run **PC Guardian.exe** on the tracked PC and **Yonetici.exe** on the administrator PC. Keep WebView2Loader.dll and the _internal folder alongside both executables. Existing pairing and usage records stay in the Windows account.
