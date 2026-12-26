# Windows setup

## First launch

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

The build runs the tests first. Copy the entire output folder under release170, including the _internal directory, to the target PC. Keep both executable names unchanged. PC Guardian.exe starts the client and Yonetici.exe starts the panel.

## Personal data

Do not include local settings, pairing codes, user records, messages, credentials, logs or private keys in issues or pull requests. The [architecture guide](ARCHITECTURE.md) describes where records live.
