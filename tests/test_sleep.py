"""Tests for the sleep rework (timed sleep)."""

import random
import unittest
from datetime import datetime, timedelta, timezone

from petaverse import Pet, content
from petaverse.actions import sleep, wake, refresh_sleep
from petaverse.simulation import simulate


class SleepDurationTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    def test_duration_at_energy_50(self):
        """Duration at energy 50: 0.02 * (100-50)^2 = 50 minutes."""
        pet = Pet(name="Mochi", energy=50)
        result = sleep(pet, now=self.now)
        self.assertTrue(result.success)
        started = datetime.fromisoformat(pet.sleep["started"])
        until = datetime.fromisoformat(pet.sleep["until"])
        delta_min = (until - started).total_seconds() / 60
        self.assertAlmostEqual(delta_min, 50.0, delta=1)

    def test_duration_at_energy_20(self):
        """Duration at energy 20: 0.02 * (100-20)^2 = 128 minutes."""
        pet = Pet(name="Mochi", energy=20)
        result = sleep(pet, now=self.now)
        self.assertTrue(result.success)
        started = datetime.fromisoformat(pet.sleep["started"])
        until = datetime.fromisoformat(pet.sleep["until"])
        delta_min = (until - started).total_seconds() / 60
        self.assertAlmostEqual(delta_min, 128.0, delta=1)

    def test_duration_at_energy_0(self):
        """Duration at energy 0: 0.02 * 100^2 = 200, capped at 180."""
        pet = Pet(name="Mochi", energy=0)
        result = sleep(pet, now=self.now)
        self.assertTrue(result.success)
        started = datetime.fromisoformat(pet.sleep["started"])
        until = datetime.fromisoformat(pet.sleep["until"])
        delta_min = (until - started).total_seconds() / 60
        self.assertAlmostEqual(delta_min, 180.0, delta=1)

    def test_cosy_bed_shortens_sleep(self):
        """Cosy Bed multiplies duration by 0.8."""
        pet = Pet(name="Mochi", energy=50, inventory={"cosy_bed": 1})
        result = sleep(pet, now=self.now)
        self.assertTrue(result.success)
        started = datetime.fromisoformat(pet.sleep["started"])
        until = datetime.fromisoformat(pet.sleep["until"])
        delta_min = (until - started).total_seconds() / 60
        self.assertAlmostEqual(delta_min, 40.0, delta=1)  # 50 * 0.8


class EarlyWakeTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    def test_early_wake_partial_recovery(self):
        """Early wake gives 60% of proportional gain."""
        pet = Pet(name="Mochi", energy=40)
        sleep(pet, now=self.now)
        # Sleep duration at energy 40: 0.02 * 60^2 = 72 min
        # Wake after 36 minutes (50%)
        early = self.now + timedelta(minutes=36)
        result = wake(pet, now=early)
        self.assertTrue(result.success)
        # Full gain = 60, 50% elapsed = 30, 60% of that = 18
        # Energy = 40 + 18 = 58
        self.assertEqual(pet.energy, 58)

    def test_early_wake_happiness_penalty(self):
        """Early wake reduces happiness by 5."""
        pet = Pet(name="Mochi", energy=40, happiness=70)
        sleep(pet, now=self.now)
        early = self.now + timedelta(minutes=36)
        wake(pet, now=early)
        self.assertEqual(pet.happiness, 65)  # 70 - 5

    def test_early_wake_hunger_half_rate(self):
        """Hunger increases at half rate during sleep."""
        pet = Pet(name="Mochi", energy=40, hunger=30)
        sleep(pet, now=self.now)
        # 36 minutes = 0.6 hours
        # Half rate: 0.5 * 4.0 * 0.6 = 1.2
        early = self.now + timedelta(minutes=36)
        wake(pet, now=early)
        self.assertEqual(pet.hunger, 31)  # 30 + 1.2 rounded


class SleepCompleteOfflineTests(unittest.TestCase):
    def test_sleep_completes_while_away(self):
        """Sleep that finishes while away gives full energy and recap."""
        pet = Pet(name="Mochi", energy=40)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        sleep(pet, now=now)
        
        # Sleep duration ~72 min. Simulate 2 hours later.
        later = now + timedelta(hours=2)
        result = simulate(pet, later)
        
        self.assertEqual(pet.energy, 100)
        self.assertIsNone(pet.sleep["until"])
        # Should have recap message about sleeping through
        self.assertTrue(any("slept through" in m for m in result.messages))

    def test_half_hunger_while_asleep(self):
        """Hunger drains at half rate while asleep."""
        pet = Pet(name="Mochi", energy=40, hunger=30)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        sleep(pet, now=now)
        
        # 1 hour later (60 min) - still asleep (72 min duration)
        later = now + timedelta(hours=1)
        simulate(pet, later)
        
        # Normal hunger rate: 4.0/hr. Half rate: 2.0/hr.
        # Hunger should be 30 + 2 = 32
        self.assertEqual(pet.hunger, 32)

    def test_actions_refused_while_asleep(self):
        """Feed, play, rest, sleep refused while asleep."""
        from petaverse.actions import feed, play, rest
        
        pet = Pet(name="Mochi", energy=40, hunger=50, health=80)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        sleep(pet, now=now)
        
        self.assertFalse(feed(pet, now=now).success)
        self.assertFalse(play(pet, now=now).success)
        self.assertFalse(rest(pet, now=now).success)
        self.assertFalse(sleep(pet, now=now).success)  # already asleep

    def test_wake_allowed_while_asleep(self):
        """Wake is the only action allowed while asleep."""
        pet = Pet(name="Mochi", energy=40)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        sleep(pet, now=now)
        
        result = wake(pet, now=now + timedelta(minutes=10))
        self.assertTrue(result.success)


class SleepOfflineCapTests(unittest.TestCase):
    def test_offline_cap_respects_sleep(self):
        """One-week cap applies to total elapsed including sleep."""
        pet = Pet(name="Mochi", energy=40, hunger=30, happiness=70, health=100)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        sleep(pet, now=now)
        
        # 10 days later (beyond 1 week cap)
        later = now + timedelta(days=10)
        result = simulate(pet, later)
        
        # Should cap at 1 week (168 hours)
        self.assertTrue(any("168" in m or "1 week" in m or "capped" in m.lower() for m in result.messages))
        # Stats should not have decayed beyond 1 week


class RefreshSleepTests(unittest.TestCase):
    def test_refresh_sleep_progresses_energy(self):
        """refresh_sleep advances energy linearly during sleep."""
        pet = Pet(name="Mochi", energy=40)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        sleep(pet, now=now)
        
        # 36 minutes later (50% of 72 min)
        later = now + timedelta(minutes=36)
        result = refresh_sleep(pet, now=later)
        
        # Energy should be halfway: 40 + 0.5 * 60 = 70
        self.assertEqual(pet.energy, 70)
        self.assertIsNone(result)  # sleep not complete

    def test_refresh_sleep_completes(self):
        """refresh_sleep completes sleep when time is up."""
        pet = Pet(name="Mochi", energy=40)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        sleep(pet, now=now)
        
        # 80 minutes later (past 72 min duration)
        later = now + timedelta(minutes=80)
        result = refresh_sleep(pet, now=later)
        
        self.assertEqual(pet.energy, 100)
        self.assertIsNone(pet.sleep["until"])
        self.assertIsNotNone(result)
        self.assertTrue(result.success)


if __name__ == "__main__":
    unittest.main()
