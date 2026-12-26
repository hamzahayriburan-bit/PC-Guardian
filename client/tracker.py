import json
import math
import uuid
import time
from pathlib import Path
from datetime import date


DATA_DIR = Path.home() / "AppData" / "Local" / "PCGuardian"
DATA_FILE = DATA_DIR / "usage.json"


def clean_note(text):
    if not isinstance(text, str) or len(text) > 160 or "\x00" in text:
        raise ValueError("Mesaj en fazla 160 karakter olabilir.")
    text.encode("utf-8")
    return " ".join(text.split())


class UsageTracker:
    def __init__(self, daily_limit_minutes=180, path=None):
        self.path = path or DATA_FILE
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        self.deadline = 0
        self.base = int(daily_limit_minutes)
        self.bonus = 0
        self.deducted = 0
        self.requested = 0
        self.request_id = None
        self.reason = ''
        self.used_seconds = 0.0
        self.last_tick = time.monotonic()
        self.counting = False
        self.today = date.today().isoformat()

        self.history = {}
        self.load()

    def load(self):
        if not self.path.exists():
            return

        try:
            with open(self.path, "r", encoding="utf-8") as file:
                data = json.load(file)

            self.base = int(data.get("base", self.base))
            self.history = {date.fromisoformat(day).isoformat(): int(seconds)
                            for day, seconds in data.get("history", {}).items()}
            if data.get("date") and data["date"] < self.today:
                self.archive(data["date"], data.get("used_seconds", 0))
            if data.get("date") == self.today:
                self.deadline = float(data.get("deadline", 0))
                self.requested = int(data.get("requested", 0))
                if self.requested:
                    reason = data.get("reason", "")
                    if isinstance(reason, str):
                        self.reason = reason[:160]
                    self.request_id = data.get("request_id") or uuid.uuid4().hex
                self.deducted = max(0, int(data.get("deducted", 0)))
                self.bonus = float(data.get("bonus", 0))
                self.used_seconds = max(
                    0.0, float(data.get("used_seconds", 0))
                )
            else:
                self.save()
        except (ValueError, TypeError, AttributeError):
            self.path.replace(self.path.with_suffix(f".{time.time_ns()}.broken"))
            self.used_seconds = 0.0

    def archive(self, day, seconds):
        self.history[day] = int(seconds)
        self.history = dict(sorted(self.history.items())[-29:])

    def daily(self):
        return {**self.history, self.today: self.get_used()}

    def save(self):
        temporary = self.path.with_suffix(".tmp")
        data = {
            "reason": self.reason, "request_id": self.request_id, "deadline": self.deadline, "date": self.today, "requested": self.requested,
            "base": self.base, "bonus": self.bonus, "deducted": self.deducted,
            "used_seconds": self.used_seconds, "history": self.history,
        }

        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)

        temporary.replace(self.path)

    def ensure_today(self):
        today = date.today().isoformat()
        if today == self.today:
            return False
        self.archive(self.today, self.used_seconds)
        self.today = today
        self.deadline = self.requested = self.bonus = self.deducted = 0
        self.request_id = None
        self.reason = ""
        self.used_seconds = 0.0
        self.last_tick = time.monotonic()
        self.save()
        return True

    def set_counting(self, enabled):
        self.ensure_today()
        now = time.monotonic()
        elapsed = now - self.last_tick
        self.last_tick = now
        previous = self.today, self.used_seconds
        if self.counting and self.used_seconds < self.daily_limit and 0 < elapsed <= 5:
            # Skip long gaps such as system sleep.
            self.used_seconds = min(self.daily_limit, self.used_seconds + elapsed)

        self.counting = bool(enabled) and self.used_seconds < self.daily_limit
        if previous != (self.today, self.used_seconds):
            self.save()

    def update(self):
        self.set_counting(self.counting)

    def get_remaining(self):
        self.ensure_today()
        return max(0, self.daily_limit - self.get_used())

    def get_used(self):
        self.ensure_today()
        return int(self.used_seconds)

    @property
    def daily_limit(self):
        return max(0, round((self.base + self.bonus) * 60) - self.deducted)

    def grace(self):
        return max(0, math.ceil(self.deadline - time.time()))

    def command(self, action, minutes=0):
        self.ensure_today()
        if action != "status":
            if type(minutes) is not int or not 1 <= minutes <= 1440:
                raise ValueError("1–1440 dakika girin.")
            old = self.base, self.bonus, self.requested, self.deadline, self.request_id, self.reason, self.deducted
            if action == "limit":
                self.base = minutes
            elif action == "subtract":
                self.deducted += min(minutes * 60, self.get_remaining())
            elif action == "add":
                self.requested = 0
                self.request_id = None
                self.reason = ""
                # Preserve consumed time even if the limit was lowered below usage.
                deficit = max(0, self.used_seconds - self.daily_limit)
                self.bonus += minutes + deficit / 60
            else:
                raise ValueError("Geçersiz işlem")
            if self.get_remaining():
                self.deadline = 0
            try:
                self.save()
            except OSError:
                self.base, self.bonus, self.requested, self.deadline, self.request_id, self.reason, self.deducted = old
                raise
        return dict(day=self.today, deducted=self.deducted, reason=self.reason, request_id=self.request_id, grace=self.grace(), requested=self.requested, base=self.base, bonus=round(self.bonus, 2),
                    remaining=self.get_remaining(), used=self.get_used())

    def ask(self, minutes, reason=''):
        self.ensure_today()
        if type(minutes) is not int or not 0 <= minutes <= 1440:
            raise ValueError("Geçersiz süre")
        old = self.requested, self.request_id, self.reason
        self.reason = clean_note(reason) if minutes else ''
        self.requested = minutes
        self.request_id = uuid.uuid4().hex if minutes else None
        try:
            self.save()
        except OSError:
            self.requested, self.request_id, self.reason = old
            raise

    def set_limit(self, minutes):
        self.command("limit", minutes)
    def pause(self):
        self.set_counting(False)

    def resume(self):
        self.set_counting(True)

    def is_expired(self):
        return self.get_remaining() <= 0






class Budgets:
    def __init__(self, normal, games, notify=None):
        self.notify = notify
        self.normal = normal
        self.games = games

    def command(self, action, minutes=0, reply=""):
        reply = clean_note(reply)
        if not isinstance(action, str):
            raise ValueError("Geçersiz işlem")
        self.normal.ensure_today()
        self.games.ensure_today()
        decision, _, ident = action.partition(":")
        removed = None
        if decision in ("approve", "reject", "game_approve", "game_reject"):
            target = self.games if decision.startswith("game_") else self.normal
            if not ident or target.request_id != ident or not target.requested or minutes != target.requested:
                return {**self.command("status"), "stale": True}
            requested = target.requested
            if decision.endswith("approve"):
                target.command("add", target.requested)
            else:
                target.ask(0)
            if self.notify:
                self.notify(target is self.games, decision.endswith("approve"), requested, reply)
        elif decision in ("subtract", "game_subtract"):
            target = self.games if decision == "game_subtract" else self.normal
            if ident and ident != target.today:
                return {**self.command("status"), "day_changed": True}
            before = target.deducted
            target.command("subtract", minutes)
            removed = target.deducted - before
        elif action in ("game_add", "game_limit", "add", "limit", "status"):
            target = self.games if action.startswith("game_") else self.normal
            pending = target.requested
            target.command(action.removeprefix("game_"), minutes)
            if self.notify and pending and action in ("add", "game_add"):
                self.notify(target is self.games, True, minutes)
        else:
            raise ValueError("Geçersiz işlem")
        normal, games = self.normal.daily(), self.games.daily()
        days = sorted(normal.keys() | games.keys(), reverse=True)[:30]
        return {"removed": removed, **self.normal.command("status"), "game": self.games.command("status"),
                "history": [[day, normal.get(day, 0), games.get(day, 0)] for day in days]}
