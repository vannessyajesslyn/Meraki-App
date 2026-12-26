"""Points and streaks for Meraki (logic only, no drawing - like assignment_tracker.py).

How you earn points
    finish a 50-minute focus session ........ +20
    finish a whole pomodoro (both sessions) .. +30 bonus
    tick an assignment done on time ......... +15   (late: +5)
    tick a project sub-task ................. +5
    finish a whole project .................. +25
    streak bonus, once a day ................ +2 per streak day (max +20)

Every reward has a KEY (e.g. "assign:Essay|2026-12-01 23:59"), so the same
thing can't be rewarded twice. Unticking something takes its points back,
so you can't farm points by ticking and unticking.

Spending: points are also money for the Themes shop. `points` is everything
you ever earned (it sets your level, which never drops when you buy);
`balance()` is what you can still spend (earned minus spent).

Streak = how many days in a row you earned at least one point. Today counts
as soon as you earn something; until then, yesterday's streak is still alive.

    rewards = Rewards("rewards.json")
    rewards.award("session:2026-12-23:1", 20, "focus session")   # -> 20 (or 0 if already given)
    rewards.revoke("task:I2P|Make slides")
    rewards.points, rewards.streak(), rewards.level(), rewards.summary()
"""
from datetime import date, timedelta

from storage import load_json, save_json

SAVE_FILE = "rewards.json"

SESSION_POINTS = 20
POMODORO_BONUS = 30
ASSIGNMENT_ON_TIME = 15
ASSIGNMENT_LATE = 5
SUBTASK_POINTS = 5
PROJECT_POINTS = 25
STREAK_BONUS_PER_DAY, STREAK_BONUS_MAX = 2, 20
POINTS_PER_LEVEL = 100


class Rewards:
    def __init__(self, save_file=SAVE_FILE, today=None):
        self.save_file = save_file
        self._today = today                    # only set by tests, to pretend it's another day
        data = load_json(save_file, {})
        self.points = int(data.get("points", 0))
        self.days = dict(data.get("days", {}))          # "2026-12-23" -> points earned that day
        self.awarded = dict(data.get("awarded", {}))    # key -> {"points": n, "date": "..."}
        self.best_streak = int(data.get("best_streak", 0))
        self.spent = int(data.get("spent", 0))
        self.unlocked = list(data.get("unlocked", ["default"]))   # theme ids you own
        self.theme = data.get("theme", "default")                  # theme in use
        self.last_message = None               # e.g. "3-day streak! +6 bonus" (pages show it)

    # ---------------- saving ----------------
    def to_dict(self):
        return {"points": self.points, "days": self.days, "awarded": self.awarded,
                "best_streak": self.best_streak, "spent": self.spent,
                "unlocked": self.unlocked, "theme": self.theme}

    def save(self):
        save_json(self.save_file, self.to_dict())

    def today(self):
        return self._today or date.today().isoformat()

    # ---------------- earning and losing points ----------------
    def award(self, key, points, reason=""):
        """Give `points` once for `key`. Returns the points given (0 if already given)."""
        if key in self.awarded or points <= 0:
            return 0
        today = self.today()
        new_day = self.days.get(today, 0) == 0
        self.awarded[key] = {"points": points, "date": today, "reason": reason}
        self.points += points
        self.days[today] = self.days.get(today, 0) + points
        self.last_message = None
        if new_day:                            # first points today -> streak bonus
            streak = self.streak()
            self.best_streak = max(self.best_streak, streak)
            if streak >= 2:
                bonus = min(streak * STREAK_BONUS_PER_DAY, STREAK_BONUS_MAX)
                self.awarded[f"streak:{today}"] = {"points": bonus, "date": today,
                                                   "reason": "streak bonus"}
                self.points += bonus
                self.last_message = f"{streak}-day streak! +{bonus} bonus"
        self.save()
        return points

    def revoke(self, key):
        """Take back the points for `key` (when something is unticked)."""
        info = self.awarded.pop(key, None)
        if info is None:
            return 0
        self.points -= info["points"]
        day = info["date"]
        if day in self.days:
            self.days[day] -= info["points"]
            if self.days[day] <= 0:            # nothing left that day -> no streak, no bonus
                del self.days[day]
                bonus = self.awarded.pop(f"streak:{day}", None)
                if bonus:
                    self.points -= bonus["points"]
        self.points = max(0, self.points)
        self.save()
        return info["points"]

    def has(self, key):
        return key in self.awarded

    # ---------------- spending (Themes shop) ----------------
    def balance(self):
        """Points you can still spend (never shown below 0)."""
        return max(0, self.points - self.spent)

    def owns(self, item):
        return item in self.unlocked

    def buy(self, item, cost):
        """Spend `cost` points to unlock `item`. Returns True if it worked."""
        if self.owns(item):
            return True
        if self.balance() < cost:
            return False
        self.spent += cost
        self.unlocked.append(item)
        self.save()
        return True

    def use_theme(self, item):
        if self.owns(item):
            self.theme = item
            self.save()

    # ---------------- reading ----------------
    def streak(self):
        """Days in a row with points, ending today (or yesterday, if nothing yet today)."""
        day = date.fromisoformat(self.today())
        if self.days.get(day.isoformat(), 0) <= 0:
            day -= timedelta(days=1)           # today isn't over yet: yesterday still counts
        count = 0
        while self.days.get(day.isoformat(), 0) > 0:
            count += 1
            day -= timedelta(days=1)
        return count

    def today_points(self):
        return self.days.get(self.today(), 0)

    def level(self):
        return 1 + self.points // POINTS_PER_LEVEL

    def to_next_level(self):
        return POINTS_PER_LEVEL - self.points % POINTS_PER_LEVEL

    def summary(self):
        return (f"Level {self.level()} - {self.to_next_level()} pts to level {self.level() + 1}"
                f" - best streak {max(self.best_streak, self.streak())} days")

    def badge(self):
        """(streak, spendable points, level) for the homepage badge."""
        return self.streak(), self.balance(), self.level()


if __name__ == "__main__":
    # quick demo: three days in a row, then a day off
    import os
    for d, keys in (("2026-12-20", ["a"]), ("2026-12-21", ["b"]), ("2026-12-22", ["c", "d"])):
        r = Rewards("demo_rewards.json", today=d)
        for k in keys:
            r.award(k, 20, "demo")
        print(d, "points", r.points, "streak", r.streak(), r.last_message or "")
    print("next day, nothing yet -> streak", Rewards("demo_rewards.json", today="2026-12-23").streak())
    print("two days later -> streak", Rewards("demo_rewards.json", today="2026-12-24").streak())
    os.remove("demo_rewards.json")
