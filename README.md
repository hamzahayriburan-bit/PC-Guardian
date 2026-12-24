# PC Guardian

**Two daily time budgets, one Windows desktop.** PC Guardian tracks everyday computer use and gaming separately. A second Windows PC on the same local network can review time requests, adjust limits and see recent usage. The interface is in Turkish.

![PC Guardian showing 2 hours 8 minutes of normal use left while a game is running](docs/screenshots/client.png)

## Why I built it

I wanted to answer a practical question at home. If a game is open, how much time is left for everything else? A single screen timer could not answer that. I chose separate budgets and added a way to ask for a few more minutes to finish a match without leaving the game to find an administrator.

## How it works

| Situation | Everyday use | Gaming |
| --- | --- | --- |
| Active, no game detected | Counts down | Paused |
| Active, a game is open | Paused | Counts down |
| Idle for five minutes or Windows locked | Paused | Paused |
| Local midnight | Resets to 180 min by default | Resets to 120 min by default |

A detected game counts even when minimized. Daily limits persist, while bonus minutes expire at midnight. The client warns at 15 and 5 minutes remaining.

### A request from start to finish

1. The user chooses **Ek süre iste**, selects a category and enters a duration and optional reason.
2. The administrator receives a desktop notification, even with the panel in the system tray. They can accept or decline and write a reply.
3. The client checks the request ID, saves the result and displays the decision. If the same approval arrives twice, only the first one adds minutes.

<details>
<summary>View the administrator panel with a pending 15-minute request</summary>

![Administrator panel with separate gaming and everyday limits and quick time buttons](docs/screenshots/admin.png)

</details>

Both screenshots show the application running with sample data.

## Run locally

Use Windows 10 or 11 with a desktop session, Python 3.12 including Tk, and PowerShell. See the [setup guide](docs/SETUP.md) for pairing and packaging.

```powershell
Set-Location client
py -3.12 -m venv .runtime
.\.runtime\Scripts\python.exe -m pip install -r requirements.txt
.\.runtime\Scripts\python.exe main.py
```

Run the administrator panel from the same directory on the second PC after setting up its environment.

```powershell
.\.runtime\Scripts\python.exe main.py --admin
```

## Scope and limitations

- Use only on devices you manage, with the knowledge of the people using them. Remote management stays off until configured.
- When everyday time expires, the app requests a Windows lock once. The user can sign in again. Closing the application stops tracking.
- When gaming time expires during a game, a five-minute grace period gives the player time to save. The app then requests a normal window close for supported games. A game can refuse or ask for confirmation. Progress is never saved automatically.
- Process names and installation folders are imperfect signals. A background game can keep everyday time paused. Usage reports track recorded budget consumption and exclude time beyond an exhausted budget.
- The panel must be connected for live notifications. An interruption alone cannot identify its cause.

[Architecture and data handling](docs/ARCHITECTURE.md) · [Installation and testing](docs/SETUP.md)

## Development and AI disclosure

I defined the requirements, chose the workflows, tested the application on Windows and reported issues, including missed Roblox detection and idle recovery. I used **OpenAI Codex** to generate the implementation, automated tests, packaging scripts and documentation. I directed the iterations and evaluated the results. This is an AI-assisted learning project, and I am still building my understanding of the code.

One example of that process was the game detector. My first tests showed that a short list of executable names missed Roblox. The revised detector recognizes additional names and uses visible game windows in Steam and Xbox installation folders as a fallback. The automatic close feature uses a narrower list because guessing wrong there could interrupt unrelated work.
