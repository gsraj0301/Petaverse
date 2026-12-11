#!/usr/bin/env python3
"""Balancing script for Petaverse Phase 2.

Drives the game logic with injected time and RNG to simulate three player
archetypes over 30 days and prints key metrics. Not shipped in the wheel.
"""

from __future__ import annotations

import random
import sys
from datetime import datetime, timedelta, timezone

# Ensure we import from the source tree
sys.path.insert(0, "src")

from petaverse import Pet, content, simulate
from petaverse.actions import feed, rest, sleep, refresh_sleep
from petaverse.economy import award_coins, buy, use_item, owns
from petaverse.minigame import offer, resolve, rank_activities
from petaverse.story import due_beat, advance

BASE = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
SIM_DAYS = 30
SEED = 42


class Player:
    """Base class for scripted players."""

    def __init__(self, name: str, species: str, primary: str, rng: random.Random):
        self.name = name
        self.pet = Pet(name=name, species=species, primary=primary)
        self.rng = rng
        self.coins_earned = 0
        self.coins_spent = 0
        self.sickness_days = 0
        self.reveal_day = None

    def feed_if_needed(self, now):
        if self.pet.hunger >= 40:
            feed(self.pet, now=now)

    def rest_if_needed(self, now):
        if self.pet.health < 100 or self.pet.sick:
            rest(self.pet, now=now)

    def maybe_advance_story(self, now):
        beat = due_beat(self.pet, now)
        if beat is not None:
            advance(self.pet, now, self.rng)

    def track_coins(self, before_coins):
        delta = self.pet.coins - before_coins
        if delta >= 0:
            self.coins_earned += delta
        else:
            self.coins_spent += -delta


class CasualPlayer(Player):
    """1 session/day, 3 rounds, feeds when hungry."""

    def run(self):
        for day in range(SIM_DAYS):
            now = BASE + timedelta(days=day, hours=12)
            before = self.pet.coins

            simulate(self.pet, now)

            # Morning care
            self.feed_if_needed(now)
            self.rest_if_needed(now)

            # Story
            self.maybe_advance_story(now)

            # Mini-game: 3 rounds
            for _ in range(3):
                if self.pet.energy < content.MINIGAME_MIN_ENERGY or self.pet.sick:
                    break
                activities = offer(self.pet, self.rng)
                ranked = rank_activities(self.pet)
                chosen = next(a for a in ranked if a in activities)
                resolve(self.pet, chosen, self.rng, now)

            # Evening sleep if tired
            if self.pet.energy < 60:
                sleep(self.pet, now=now + timedelta(hours=12))
                refresh_sleep(self.pet, now + timedelta(hours=18))

            self.track_coins(before)

            if self.pet.sick:
                self.sickness_days += 1

            if self.pet.story.get("beat", 0) >= 4 and self.reveal_day is None:
                self.reveal_day = day + 1

        return self.report()

    def report(self):
        return {
            "archetype": "casual",
            "final_level": self.pet.level,
            "final_bond": self.pet.bond,
            "total_coins_earned": self.coins_earned,
            "total_coins_spent": self.coins_spent,
            "net_coins": self.coins_earned - self.coins_spent,
            "sickness_days": self.sickness_days,
            "reveal_day": self.reveal_day,
        }


class OptimalPlayer(Player):
    """Plays every sleep cycle, maximises rounds before the half-payout cut.

    The payout halves after ``HALF_PAYOUT_AFTER_ROUND`` rounds per UTC day, so an
    optimal player plays exactly that many full-payout rounds and then stops for
    the day rather than grinding half-payout rounds.
    """

    def _rounds_today(self, now):
        daily = self.pet.daily or {}
        if daily.get("date") != now.date().isoformat():
            return 0
        return int(daily.get("rounds", 0))

    def run(self):
        for day in range(SIM_DAYS):
            # Session every ~2 hours awake (roughly 12 sessions/day)
            for session in range(12):
                now = BASE + timedelta(days=day, hours=session * 2)
                before = self.pet.coins

                simulate(self.pet, now)

                # Care
                self.feed_if_needed(now)
                self.rest_if_needed(now)

                # Story
                self.maybe_advance_story(now)

                # Mini-game: play only full-payout rounds for the day.
                while self._rounds_today(now) < content.HALF_PAYOUT_AFTER_ROUND:
                    if self.pet.energy < content.MINIGAME_MIN_ENERGY or self.pet.sick:
                        break
                    activities = offer(self.pet, self.rng)
                    ranked = rank_activities(self.pet)
                    chosen = next(a for a in ranked if a in activities)
                    result = resolve(self.pet, chosen, self.rng, now)
                    if not result.success:
                        break

                # Sleep if energy low
                if self.pet.energy < 40:
                    sleep(self.pet, now=now)
                    until = datetime.fromisoformat(self.pet.sleep["until"])
                    simulate(self.pet, until)

                self.track_coins(before)

            # End of day sim to next morning
            end_of_day = BASE + timedelta(days=day + 1, hours=12)
            simulate(self.pet, end_of_day)

            if self.pet.sick:
                self.sickness_days += 1

            if self.pet.story.get("beat", 0) >= 4 and self.reveal_day is None:
                self.reveal_day = day + 1

        return self.report()

    def report(self):
        return {
            "archetype": "optimal",
            "final_level": self.pet.level,
            "final_bond": self.pet.bond,
            "total_coins_earned": self.coins_earned,
            "total_coins_spent": self.coins_spent,
            "net_coins": self.coins_earned - self.coins_spent,
            "sickness_days": self.sickness_days,
            "reveal_day": self.reveal_day,
        }


class AbsentPlayer(Player):
    """Plays 2 days, vanishes 5, repeats."""

    def run(self):
        cycle = 7
        for day in range(SIM_DAYS):
            in_cycle = day % cycle
            now = BASE + timedelta(days=day, hours=12)
            before = self.pet.coins

            simulate(self.pet, now)

            if in_cycle < 2:  # active days
                self.feed_if_needed(now)
                self.rest_if_needed(now)
                self.maybe_advance_story(now)

                for _ in range(3):
                    if self.pet.energy < content.MINIGAME_MIN_ENERGY or self.pet.sick:
                        break
                    activities = offer(self.pet, self.rng)
                    ranked = rank_activities(self.pet)
                    chosen = next(a for a in ranked if a in activities)
                    resolve(self.pet, chosen, self.rng, now)

                if self.pet.energy < 60:
                    sleep(self.pet, now=now + timedelta(hours=12))
                    refresh_sleep(self.pet, now + timedelta(hours=18))

            self.track_coins(before)

            if self.pet.sick:
                self.sickness_days += 1

            if self.pet.story.get("beat", 0) >= 4 and self.reveal_day is None:
                self.reveal_day = day + 1

        return self.report()

    def report(self):
        return {
            "archetype": "absent",
            "final_level": self.pet.level,
            "final_bond": self.pet.bond,
            "total_coins_earned": self.coins_earned,
            "total_coins_spent": self.coins_spent,
            "net_coins": self.coins_earned - self.coins_spent,
            "sickness_days": self.sickness_days,
            "reveal_day": self.reveal_day,
            "final_health": self.pet.health,
            "recoverable": self.pet.health > 0 and self.pet.happiness > 0,
        }


def main():
    rng = random.Random(SEED)
    results = []

    for cls, args in [
        (CasualPlayer, ("Casual", "cat", "curious")),
        (OptimalPlayer, ("Optimal", "dog", "playful")),
        (AbsentPlayer, ("Absent", "parrot", "lazy")),
    ]:
        player = cls(*args, rng)
        report = player.run()
        results.append(report)
        print(f"\n=== {report['archetype'].upper()} ===")
        for k, v in report.items():
            print(f"  {k}: {v}")

    # Targets
    print("\n=== TARGET CHECKS ===")
    casual = next(r for r in results if r["archetype"] == "casual")
    optimal = next(r for r in results if r["archetype"] == "optimal")
    absent = next(r for r in results if r["archetype"] == "absent")

    ok = True
    if casual["reveal_day"] is None or not (14 <= casual["reveal_day"] <= 21):
        print(f"  FAIL: Casual reveal day {casual['reveal_day']} not in 14..21")
        ok = False
    if optimal["reveal_day"] is not None and optimal["reveal_day"] < 7:
        print(f"  FAIL: Optimal reveal day {optimal['reveal_day']} < 7")
        ok = False
    if optimal["total_coins_earned"] / SIM_DAYS > 250:
        print(f"  FAIL: Optimal coins/day {optimal['total_coins_earned'] / SIM_DAYS:.0f} > 250")
        ok = False
    if not absent["recoverable"]:
        print(f"  FAIL: Absent ended in unrecoverable state (health={absent['final_health']})")
        ok = False

    if ok:
        print("  ALL TARGETS MET")
    else:
        print("  SOME TARGETS MISSED — tune constants in content.py")
        sys.exit(1)


if __name__ == "__main__":
    main()