# Windows setup

## Windows package and migration

For the animated dashboard use 64-bit Windows and [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). With automatic updates enabled in 1.8.x, wait for the ready indicator, exit via the tray and reopen the app. For a manual install, follow the steps below.

Exit old instances from the tray. Extract the entire 2.0.1 ZIP once per PC. Open Yonetici.exe on the administrator PC and PC Guardian.exe on the tracked PC. Keep the folder. Existing usage and pairing data stay in the Windows account. Enable startup again on each PC. After signing in to the panel, confirm **Windows ile başlat ve otomatik bağlan**. Check the tray after Windows sign-in.

Select **Güncellemeler** and confirm on each computer to enable automatic downloads. Click the same button again to disable downloads or check immediately. A ready update launches when you fully exit and reopen the program, including through Windows startup. Closing to the tray leaves the current version running. This applies to packaged builds only. The update check contacts GitHub over HTTPS and sends no usage records or credentials.

Packages live under %LOCALAPPDATA%\Programs\PCGuardian. Keep the version registered for startup. The updates branch holds latest.json and versioned ZIPs. To publish a new build, update versions, build and test, then run client/sign_package.py with the ZIP and the publisher key path. Publish both output files to the updates branch. Keep the private key offline between releases. Forks should change the feed URL and embed their own public key.

## First launch from source

1. Install Python 3.12 with Tcl/Tk. Open PowerShell in the repository root and follow the [README](../README.md) commands on both computers.
2. Run the client on the PC whose time you want to track. It starts counting right away. If you only want to evaluate the code, run the tests below instead.
3. In **Uzaktan yönetim**, choose a unique password of at least 12 characters. Keep the displayed device code available for comparison.
4. On the other PC run the administrator panel. Choose the detected device or enter the local IPv4 address and device code manually. Compare the full code on both screens before confirming. Cancel if the codes differ.
5. Sign in with the application password. Select **Normal kullanım** or **Oyun** before editing a limit or adding minutes. **Kullanım geçmişi** opens daily totals and connection events.

Use a trusted private network. Discovery uses UDP 47836 and management uses TCP 47836. If discovery fails, try the manual address. Do not forward these ports to the public internet.

## Adjusting time in 1.7.0

Update both PCs. If you move the application folder, turn automatic startup off in the old copy and back on in the new copy. Keep the existing Windows account to reuse its saved records.

| Control | Effect |
| --- | --- |
| + Bugüne ekle | Add the entered minutes to the selected category today |
| − Bugünden düş | Deduct up to the remaining time today |
| Günlük limiti değiştir | Change the recurring daily allowance |
| +15 / +30 / +60 | Add a preset number of minutes today |

The panel shows the client date and the amount deducted as hours, minutes and seconds. If midnight passes before a dated deduction reaches the client, the client rejects that deduction. Check the new balance before submitting another change.

## Desktop behavior

Closing the window minimizes it to the system tray. Use the tray menu to exit. Client startup is optional. The panel can also start with Windows and automatically reconnect using a credential stored by Windows Credential Manager. Anyone using that Windows session could access the panel. Disable the switch before moving the application or when automatic sign-in is no longer wanted.

## Tests

Run from the client directory with the environment created in the README. The suite uses temporary records, local network connections and Tk windows. Some tests require an interactive Windows desktop.

```powershell
.\.runtime\Scripts\python.exe -m unittest -v
```

The tests cover budget transitions, separate bonus minutes, midnight resets, pairing, requests, stale approvals, notification text and simulated Windows actions. They do not establish behavior for every game, Windows login configuration or two-PC network.

## Build the portable applications

```powershell
.\.runtime\Scripts\python.exe -m pip install -r requirements-build.txt
.\Portable.ps1
```

The build runs the tests first. Copy the entire output folder under release201, including the _internal directory, to the target PC. Keep both executable names unchanged. PC Guardian.exe starts the client and Yonetici.exe starts the panel.

## Personal data

Do not include local settings, pairing codes, user records, messages, credentials, logs or private keys in issues or pull requests. The [architecture guide](ARCHITECTURE.md) describes where records live.

## Publish a release

Push the tested source to main and publish the signed package and latest.json to updates first. Then push a matching version tag (for example, v1.8.2) on the source commit. GitHub Actions verifies the tag, embedded public key signature and ZIP digest before publishing a Release with generated notes. The private key stays on the publisher's machine. Check the Actions run and Release assets before announcing the update.
