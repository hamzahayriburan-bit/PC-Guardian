# Windows setup

## Windows package and migration

For the animated dashboard use 64-bit Windows and [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/). With automatic updates enabled in 2.x, wait for the ready indicator, exit via the tray and reopen the app. For a manual install, follow the steps below.

Exit old instances from the tray. Extract the entire 3.2.0 ZIP once per PC. Open Yonetici.exe on the administrator PC and PC Guardian.exe on the tracked PC. Keep the folder. Existing usage and pairing data stay in the Windows account. Enable startup again on each PC. After signing in to the panel, confirm **Windows ile başlat ve otomatik bağlan**. Check the tray after Windows sign-in.

Select **Güncellemeler** and confirm on each computer to enable automatic downloads. Click the same button again to disable downloads or check immediately. Starting in 3.0.4, both manual and automatic checks restart the app when a newer verified package is ready. Earlier Windows builds require a final restart from Updates or a full exit and relaunch. This applies to packaged builds only. The update check contacts GitHub over HTTPS and sends no usage records or credentials.

Packages live under %LOCALAPPDATA%\Programs\PCGuardian. Keep the version registered for startup. The updates branch holds latest.json and versioned ZIPs. To publish a new build, update versions, build and test, then run v3/sign_package.py with the ZIP and the publisher key path. Publish both output files to the updates branch. Keep the private key offline between releases. Forks should change the feed URL and embed their own public key.

## Windows 3.2.0 controls

Connect both 3.2.0 apps before opening **Tools / Araçlar**. On the tracked PC, **Diagnostics** shows the detection source and last reset. In the connected panel, **Schedule** overrides the default daily limits until disabled. Bedtime can cross midnight. Rewards and refills do not override bedtime.

For manual tracking, copy an executable name from Task Manager → Details into **Games**, one name per line, up to 32. Avoid shared runtimes and launchers. If multiple games run, one detected title receives the recorded gaming time. Game names and usage are stored locally and included in authenticated status responses. Reports show up to 32 titles. Desktop activity alerts require a connected panel. Optional game start alerts on phones work independently.

To reset a single budget, select **Everyday** or **Gaming**, then **Reset time / Süreyi sıfırla**. Choose **Refill / Hakkı yenile** to restore today's scheduled or default allowance, or **Set remaining to 0 / Kalanı 0 yap** to end it for today. Neither action deletes recorded usage.

In **Schedule**, enable five-minute break suggestions after 60 active minutes. In **Alerts**, choose whether to send game names to phones or flag clock shifts of at least two minutes while the client runs. In **Diagnostics**, check the last contact time before relying on a disconnected panel’s readings.

Use **Backup / Yedek** to download the settings JSON and keep a copy outside the PC. After reinstalling Windows, pair the devices again, select the file, review limits and alert preferences, then confirm. The backup excludes history, credentials and phone registration. A pending restore resumes when the client starts again.

## Phone access and notification privacy

For the [mobile companion](../mobile/README.md), use the local IPv4 address at home or the tracked computer's Tailscale address on a private tailnet. Restrict TCP 47836 to trusted devices. Use the Tailscale address when subscribing if you plan to respond away from home.

Push is optional. Use a dedicated service account with only the cloudmessaging.messages.create permission. Place its JSON key at `%LOCALAPPDATA%\PCGuardian\fcm.json` on the tracked PC. Anyone with access to that Windows account can read the key. Keep it out of source control and rotate it if exposed. Configure both Firebase client apps and APNs for iOS before enabling alerts on each phone.

For time requests, Firebase receives the category, minutes, request identifier and decision. Optional activity notifications also send game names or the timestamp of a detected clock change to registered phones via Firebase. Passwords and free-text reasons stay out of notification payloads. Enabling alerts stores connection details in the phone's secure storage. Turn alerts off while online before disconnecting to unregister the phone. Decisions require a working connection to the tracked PC.

## First launch from source

1. Install the Windows Rust build prerequisites listed in the README. Open PowerShell in the repository root and follow the [README](../README.md) commands on both computers.
2. Run the client on the PC whose time you want to track. It starts counting right away. If you only want to evaluate the code, run the tests below instead.
3. In **Uzaktan yönetim**, choose a unique password of at least 12 characters. Keep the displayed device code available for comparison.
4. On the other PC run the administrator panel. Choose the detected device or enter the local IPv4 address and device code manually. Compare the full code on both screens before confirming. Cancel if the codes differ.
5. Sign in with the application password. Select **Normal kullanım** or **Oyun** before editing a limit or adding minutes. **Kullanım geçmişi** opens daily totals and connection events.

Use a trusted private network. Discovery uses UDP 47836 and management uses TCP 47836. If discovery fails, try the manual address. Do not forward these ports to the public internet.

## Adjusting time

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

## Tests and packaging

Run `v3/Build.ps1` on Windows x64. It runs the locked Cargo tests, builds the release executable and launches each role with `--self-test` before packaging. To test only the Rust modules, run `cargo test --release --locked` inside `v3/src-tauri`. Signing the ZIP separately requires Python with cryptography.

## Personal data

Do not include local settings, pairing codes, user records, messages, credentials, logs or private keys in issues or pull requests. The [architecture guide](ARCHITECTURE.md) describes where records live.

## Publish a release

Push the tested source to main and publish the signed package and latest.json to updates first. Then push a matching version tag (for example, v1.8.2) on the source commit. GitHub Actions verifies the tag, embedded public key signature and ZIP digest before publishing a Release with generated notes. The private key stays on the publisher's machine. Check the Actions run and Release assets before announcing the update.
