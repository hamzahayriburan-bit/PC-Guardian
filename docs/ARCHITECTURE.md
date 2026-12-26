# Architecture

The two applications share one Python codebase. The entry point selects the client or administrator panel at launch.

```mermaid
flowchart LR
    Input[Windows idle and lock state] --> Loop[Client update loop]
    Games[Game detection] --> Loop
    Loop --> Usage[Two daily budgets]
    Usage --> Files[(Local JSON)]
    Loop --> UI[Client UI and notifications]
    Admin[Administrator panel] <-->|TLS over TCP| Server[Local management server]
    Server <-->|Command queue| Loop
    Admin --> History[Reports and connection events]
```

## Code map

| Module | Responsibility |
| --- | --- |
| [main.py](../client/main.py) | Coordinates input samples, timer updates, UI state and notifications |
| [activity.py](../client/activity.py) and [windows.py](../client/windows.py) | Read Windows activity, process and session signals |
| [tracker.py](../client/tracker.py) | Owns the two budgets, request IDs, daily totals and JSON updates |
| [game_end.py](../client/game_end.py) | Tracks the grace period and requests a normal close on supported windows |
| [remote.py](../client/remote.py) and [transport.py](../client/transport.py) | Handle local requests and TLS transport |
| [discovery.py](../client/discovery.py) | Finds devices and stores paired addresses |
| [panel.py](../client/panel.py) and [monitor.py](../client/monitor.py) | Present controls, history and connection status |
| [approvals.py](../client/approvals.py) and [decisions.py](../client/decisions.py) | Display requests and responses on the two desktops |

## One update cycle

The client samples activity about twice a second. It charges elapsed monotonic time to the previously active budget and chooses the next state. Gaps longer than five seconds are skipped to avoid charging suspend time. The client’s local date governs resets. The tracker stores deductions in seconds separately from consumed time. A new date clears one-day adjustments, pending requests and the game grace deadline while retaining the configured daily limits.

A background server passes authenticated commands to the UI thread through a queue. The UI thread applies changes alongside timer updates. Each record is written to a temporary file and replaced. The two files are independent. A request has its own ID so that an outdated response cannot approve a replacement request.

## Trust and storage

The panel compares a device certificate fingerprint with the paired code before sending credentials. First pairing requires the operator to verify that code separately. The client stores a salted PBKDF2 password verifier and a local TLS private key. This project has not undergone an independent security audit.

The applications store records in the current Windows user's local AppData folder under PCGuardian.

| Location | Contents |
| --- | --- |
| Client | usage.json and games.json contain counters, up to 30 recorded dates and pending requests including optional reasons |
| Client | remote.json and device.pem hold management settings and private key material |
| Panel | paired.json stores remembered addresses and codes. Per-device event files keep up to 100 connection events |
| Windows Credential Manager | Optional administrator auto-login credential |

Replies appear in a notification and are not included in usage history. Local records are accessible to the account running the application. The client is a visible desktop process and has no guarantee against local changes or termination.
