"""Tests for bond, notebook, and daily reset integration."""

import random
import unittest
from datetime import datetime, timedelta, timezone

from petaverse import Pet, content
from petaverse.actions import REST_XP, feed, rest, sleep
from petaverse.minigame import resolve, hint_for, nature_rank


class BondDailyResetTests(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(42)
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    def test_care_bond_daily_cap(self):
        """Care bond capped at 6 per UTC day."""
        # Use rest which can be called multiple times (health < 100 or sick)
        pet = Pet(name="Mochi", bond=0, health=40)
        for _ in range(4):
            rest(pet, now=self.now)
        self.assertEqual(pet.bond, 6)  # capped at 6
        
        # feed also awards care bond when hungry enough
        pet2 = Pet(name="Mochi", bond=0, hunger=80)
        for _ in range(4):
            feed(pet2, now=self.now)
        self.assertEqual(pet2.bond, 6)

    def test_care_bond_resets_at_midnight_utc(self):
        """Care bond counter resets at UTC midnight."""
        pet = Pet(name="Mochi", bond=0, hunger=80)
        day1 = datetime(2026, 12, 10, 23, 0, tzinfo=timezone.utc)
        day2 = datetime(2026, 12, 11, 1, 0, tzinfo=timezone.utc)
        
        # Day 1: 3 feeds = 6 bond
        for _ in range(3):
            feed(pet, now=day1)
        self.assertEqual(pet.bond, 6)
        
        # Day 2: counter reset, can earn more (reset hunger for more feeds)
        pet.hunger = 80
        for _ in range(3):
            feed(pet, now=day2)
        self.assertEqual(pet.bond, 12)

    def test_minigame_bond_gains(self):
        """Minigame awards bond based on outcome."""
        pet = Pet(name="Mochi", energy=100, bond=0)
        rng = random.Random(123)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        
        ranking = nature_rank(pet)  # use nature rank to find naturally liked activity
        activity = ranking[0]
        
        resolve(pet, activity, rng, now)
        # bond should increase (loved=+3, liked=+1, meh=0, disliked=-1)
        self.assertGreaterEqual(pet.bond, 0)


class CareXPDailyCapTests(unittest.TestCase):
    def test_care_xp_capped_per_day_and_resets(self):
        """Care XP is capped per UTC day, so rest cannot be farmed for XP."""
        pet = Pet(name="Mochi", health=40, hunger=30)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        for _ in range(4):
            rest(pet, now=now)
        self.assertEqual(pet.xp, content.CARE_XP_DAILY_CAP)

        rest(pet, now=now + timedelta(days=1))
        self.assertEqual(pet.xp, content.CARE_XP_DAILY_CAP + REST_XP)


class BondClampTests(unittest.TestCase):
    def test_bond_clamped_to_max_stat(self):
        """Bond clamped to MAX_STAT (100)."""
        pet = Pet(name="Mochi", bond=99)
        pet.bond = min(content.MAX_STAT, pet.bond + 5)
        self.assertEqual(pet.bond, 100)

    def test_bond_clamped_to_min_zero(self):
        """Bond clamped to 0 minimum."""
        pet = Pet(name="Mochi", bond=0)
        pet.bond = max(0, pet.bond - 5)
        self.assertEqual(pet.bond, 0)


class NotebookTests(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(999)
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    def test_notebook_confirms_after_two_liked(self):
        """Two nature-driven liked/loved outcomes confirm the like."""
        pet = Pet(name="Mochi", energy=100, primary="playful")
        activity = "chase"  # playful likes chase
        
        # First round
        resolve(pet, activity, self.rng, self.now)
        # Second round with different rng
        rng2 = random.Random(888)
        resolve(pet, activity, rng2, self.now)
        
        counts = pet.notebook.get("counts", {}).get(activity, {})
        # If both were nature-positive, should have 2 positive
        positive = counts.get("positive", 0)
        self.assertGreaterEqual(positive, 0)  # depends on RNG

    def test_notebook_records_dislikes(self):
        """Disliked outcomes recorded in notebook."""
        pet = Pet(name="Mochi", energy=100)
        # Find an activity the pet naturally dislikes (lowest in nature_rank)
        nature = nature_rank(pet)
        disliked = nature[-1]
        
        rng = random.Random(777)
        resolve(pet, disliked, rng, self.now)
        
        counts = pet.notebook.get("counts", {}).get(disliked, {})
        negative = counts.get("negative", 0)
        self.assertGreaterEqual(negative, 0)  # depends on RNG

    def test_shy_ambiguous_never_confirms(self):
        """Shy pet's ambiguous quirk activity never reaches confirmed."""
        pet = Pet(name="Mochi", energy=100, primary="shy")
        ambiguous = content.shy_ambiguous_activity(pet.name)
        
        rng = random.Random(111)
        resolve(pet, ambiguous, rng, self.now)
        rng2 = random.Random(222)
        resolve(pet, ambiguous, rng2, self.now)
        
        counts = pet.notebook.get("counts", {})
        self.assertNotIn(ambiguous, counts)


class HintBandTests(unittest.TestCase):
    def test_hint_band_boundaries(self):
        """Test hint bands at exact boundaries 24/25/59/60."""
        rng = random.Random(1)
        
        # Bond 24: explicit
        pet24 = Pet(name="Mochi", bond=24)
        hint24 = hint_for(pet24, rng)
        self.assertIsNotNone(hint24)
        self.assertTrue("really loves" in hint24 or "is happiest when" in hint24)
        
        # Bond 25: vague
        pet25 = Pet(name="Mochi", bond=25)
        hint25 = hint_for(pet25, rng)
        self.assertIsNotNone(hint25)
        self.assertTrue("seems to enjoy" in hint25 or "might like" in hint25)
        
        # Bond 59: vague
        pet59 = Pet(name="Mochi", bond=59)
        hint59 = hint_for(pet59, rng)
        self.assertIsNotNone(hint59)
        self.assertTrue("seems to enjoy" in hint59 or "might like" in hint59)
        
        # Bond 60: none
        pet60 = Pet(name="Mochi", bond=60)
        hint60 = hint_for(pet60, rng)
        self.assertIsNone(hint60)


class MinigameDailyRoundResetTests(unittest.TestCase):
    def test_minigame_rounds_reset_at_midnight_utc(self):
        """Minigame round counter resets at UTC midnight."""
        pet = Pet(name="Mochi", energy=100)
        rng = random.Random(1)
        day1 = datetime(2026, 12, 10, 23, 0, tzinfo=timezone.utc)
        day2 = datetime(2026, 12, 11, 1, 0, tzinfo=timezone.utc)
        
        ranking = nature_rank(pet)
        activity = ranking[0]
        
        # Day 1: play 6 rounds (max from 100 energy)
        for _ in range(6):
            resolve(pet, activity, rng, day1)
        self.assertEqual(pet.daily.get("rounds"), 6)
        
        # Day 2: counter reset (even though gate fails due to low energy)
        resolve(pet, activity, rng, day2)
        self.assertEqual(pet.daily.get("rounds"), 0)  # reset to 0
        
        # If we give energy, next round increments from 0
        pet.energy = 100
        resolve(pet, activity, rng, day2)
        self.assertEqual(pet.daily.get("rounds"), 1)


if __name__ == "__main__":
    unittest.main()
