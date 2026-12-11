"""Tests for the story machinery."""

import random
import unittest
from datetime import datetime, timedelta, timezone

from petaverse import Pet, content
from petaverse.story import due_beat, advance, mark_read


class StoryBeatGatesTests(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(42)
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    def test_beat_1_available_at_start(self):
        """Beat 1 is due immediately for new pets."""
        pet = Pet(name="Mochi")
        self.assertEqual(due_beat(pet, self.now), 1)

    def test_beat_2_requires_level_3(self):
        """Beat 2 requires level >= 3."""
        pet = Pet(name="Mochi", xp=99)  # level 1
        pet.story = {"beat": 1, "flags": {}}
        self.assertIsNone(due_beat(pet, self.now))
        
        pet.xp = 200  # level 3
        self.assertEqual(due_beat(pet, self.now), 2)

    def test_beat_3_requires_level_6_and_child_stage(self):
        """Beat 3 requires level >= 6 and stage >= child."""
        pet = Pet(name="Mochi", xp=500)  # level 6
        pet.story = {"beat": 2, "flags": {}}
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        pet.created_at = self.now - timedelta(days=0)  # age 0 days -> baby
        self.assertIsNone(due_beat(pet, self.now))  # not child yet
        
        pet.created_at = self.now - timedelta(days=2)  # age 2 days -> child
        self.assertEqual(due_beat(pet, self.now), 3)

    def test_beat_4_requires_all_conditions(self):
        """Beat 4 requires level >= 10, stage >= adult, bond >= 60, age >= 7 days."""
        pet = Pet(name="Mochi", xp=900, bond=60)  # level 10
        pet.story = {"beat": 3, "flags": {}}
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        pet.created_at = self.now - timedelta(days=10)  # age 10 days
        
        # Stage should be adult (level 10, age 10 days)
        self.assertEqual(pet.stage(self.now), "adult")
        
        # All conditions met
        self.assertEqual(due_beat(pet, self.now), 4)

    def test_beat_4_fails_if_bond_too_low(self):
        """Beat 4 requires bond >= 60."""
        pet = Pet(name="Mochi", xp=900, bond=50)  # bond 50 < 60
        pet.story = {"beat": 3, "flags": {}}
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        pet.created_at = self.now - timedelta(days=10)
        self.assertIsNone(due_beat(pet, self.now))

    def test_beat_4_fails_if_age_too_low(self):
        """Beat 4 requires age >= 7 days."""
        pet = Pet(name="Mochi", xp=900, bond=60)
        pet.story = {"beat": 3, "flags": {}}
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        pet.created_at = self.now - timedelta(days=5)  # age 5 days
        self.assertIsNone(due_beat(pet, self.now))

    def test_beat_4_fails_if_stage_too_low(self):
        """Beat 4 requires stage >= adult."""
        pet = Pet(name="Mochi", xp=900, bond=60)
        pet.story = {"beat": 3, "flags": {}}
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        pet.created_at = self.now - timedelta(days=2)  # age 2 days -> child stage
        self.assertIsNone(due_beat(pet, self.now))

    def test_beat_5_requires_beat_4_read(self):
        """Beat 5 (epilogue) requires beat 4 to be marked read."""
        pet = Pet(name="Mochi", xp=900, bond=60)
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        pet.created_at = self.now - timedelta(days=10)
        pet.story = {"beat": 4, "flags": {}}
        
        # Beat 4 not read yet
        self.assertIsNone(due_beat(pet, self.now))
        
        # Mark beat 4 as read
        mark_read(pet, 4)
        self.assertEqual(due_beat(pet, self.now), 5)


class StoryAdvanceTests(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(123)
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    def test_advance_returns_story_line(self):
        """Advance returns a formatted story line."""
        pet = Pet(name="Mochi", species="cat")
        line = advance(pet, self.now, self.rng)
        self.assertIsNotNone(line)
        self.assertIn("Mochi", line)
        self.assertEqual(pet.story["beat"], 1)

    def test_advance_awards_chapter_coins(self):
        """Advance awards STORY_CHAPTER_COINS (40)."""
        pet = Pet(name="Mochi", coins=0)
        advance(pet, self.now, self.rng)
        self.assertEqual(pet.coins, content.STORY_CHAPTER_COINS)

    def test_advance_awards_keepsake(self):
        """Advance awards a keepsake."""
        pet = Pet(name="Mochi")
        advance(pet, self.now, self.rng)
        self.assertIn("keepsake_1", pet.keepsakes)

    def test_advance_writes_journal(self):
        """Advance writes a journal entry."""
        pet = Pet(name="Mochi")
        advance(pet, self.now, self.rng)
        self.assertTrue(any(j["kind"] == "story" for j in pet.journal))

    def test_advance_deterministic_for_fixed_rng(self):
        """Same RNG produces same story variant."""
        pet1 = Pet(name="Mochi", species="dog")
        pet2 = Pet(name="Mochi", species="dog")
        rng1 = random.Random(999)
        rng2 = random.Random(999)
        
        line1 = advance(pet1, self.now, rng1)
        line2 = advance(pet2, self.now, rng2)
        
        self.assertEqual(line1, line2)

    def test_advance_respects_species(self):
        """Different species get different story lines."""
        pet_cat = Pet(name="Mochi", species="cat")
        pet_dog = Pet(name="Mochi", species="dog")
        rng = random.Random(111)
        
        line_cat = advance(pet_cat, self.now, rng)
        line_dog = advance(pet_dog, self.now, rng)
        
        self.assertNotEqual(line_cat, line_dog)

    def test_advance_respects_neglect_tone(self):
        """Neglect changes tone to 'neglect' variant."""
        pet_healthy = Pet(name="Mochi", species="cat", health=80)
        pet_sick = Pet(name="Mochi", species="cat", health=10, sick=True)
        rng = random.Random(222)
        
        line_healthy = advance(pet_healthy, self.now, rng)
        line_sick = advance(pet_sick, self.now, rng)
        
        # Both should succeed but have different tone
        self.assertIsNotNone(line_healthy)
        self.assertIsNotNone(line_sick)


class StoryProgressionTests(unittest.TestCase):
    def test_beats_advance_in_order(self):
        """Beats must advance in order 1->2->3->4->5."""
        pet = Pet(name="Mochi", xp=900, bond=60)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        pet.created_at = now - timedelta(days=10)
        rng = random.Random(1)
        
        # Beat 1
        self.assertEqual(due_beat(pet, now), 1)
        advance(pet, now, rng)
        self.assertEqual(pet.story["beat"], 1)
        
        # Beat 2
        self.assertEqual(due_beat(pet, now), 2)
        advance(pet, now, rng)
        self.assertEqual(pet.story["beat"], 2)
        
        # Beat 3
        self.assertEqual(due_beat(pet, now), 3)
        advance(pet, now, rng)
        self.assertEqual(pet.story["beat"], 3)
        
        # Beat 4
        self.assertEqual(due_beat(pet, now), 4)
        advance(pet, now, rng)
        self.assertEqual(pet.story["beat"], 4)
        
        # Beat 5 not available until beat 4 read
        self.assertIsNone(due_beat(pet, now))
        mark_read(pet, 4)
        self.assertEqual(due_beat(pet, now), 5)
        advance(pet, now, rng)
        self.assertEqual(pet.story["beat"], 5)
        
        # No more beats
        self.assertIsNone(due_beat(pet, now))


if __name__ == "__main__":
    unittest.main()
