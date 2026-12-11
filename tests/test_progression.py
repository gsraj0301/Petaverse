"""Tests for progression: XP, levels, and stages."""

import unittest
from datetime import datetime, timedelta, timezone

from petaverse import Pet, content
from petaverse.actions import FEED_XP, PLAY_XP, SLEEP_XP, feed, play, sleep
from petaverse.events import EVENT_XP, EVENTS, apply_event
from petaverse.progression import award_xp, level_for_xp
from petaverse.simulation import simulate


class LevelXPTests(unittest.TestCase):
    def test_level_for_xp_bounds(self):
        self.assertEqual(level_for_xp(0), 1)
        self.assertEqual(level_for_xp(99), 1)
        self.assertEqual(level_for_xp(100), 2)
        self.assertEqual(level_for_xp(1000), 11)
        self.assertEqual(level_for_xp(10**9), content.MAX_LEVEL)

    def test_level_for_xp_clamps_negative(self):
        self.assertEqual(level_for_xp(-5), 1)


class StageTests(unittest.TestCase):
    def test_stage_requires_level_and_age(self):
        self.assertEqual(content.stage_for(1, 0.0), "baby")
        self.assertEqual(content.stage_for(3, 0.0), "baby")
        self.assertEqual(content.stage_for(3, 1.0), "child")
        self.assertEqual(content.stage_for(8, 3.0), "adult")
        self.assertEqual(content.stage_for(15, 7.0), "elder")


class AwardXPTests(unittest.TestCase):
    def test_award_xp_increases_level(self):
        pet = Pet(name="Mochi")
        before = pet.level
        new = award_xp(pet, 100)
        self.assertEqual(pet.xp, 100)
        self.assertEqual(new, 2)
        self.assertEqual(pet.level, 2)
        self.assertGreater(new, before)

    def test_negative_xp_ignored(self):
        pet = Pet(name="Mochi")
        self.assertEqual(award_xp(pet, -50), pet.level)
        self.assertEqual(pet.xp, 0)


class ActionXPTests(unittest.TestCase):
    def test_xp_only_on_success(self):
        pet = Pet(name="Mochi", hunger=0)
        self.assertFalse(feed(pet).success)
        self.assertEqual(pet.xp, 0)

        pet = Pet(name="Mochi")
        self.assertTrue(feed(pet).success)
        self.assertEqual(pet.xp, FEED_XP)

        pet = Pet(name="Mochi", energy=0)
        self.assertFalse(play(pet).success)
        self.assertEqual(pet.xp, 0)

        pet = Pet(name="Mochi")
        self.assertTrue(play(pet).success)
        self.assertEqual(pet.xp, PLAY_XP)

        pet = Pet(name="Mochi", energy=100)
        self.assertFalse(sleep(pet).success)
        self.assertEqual(pet.xp, 0)

        pet = Pet(name="Mochi")
        self.assertTrue(sleep(pet).success)
        self.assertEqual(pet.xp, SLEEP_XP)

    def test_event_awards_xp(self):
        pet = Pet(name="Mochi")
        apply_event(pet, EVENTS[0])
        self.assertEqual(pet.xp, EVENT_XP)

    def test_simulate_grants_no_xp(self):
        pet = Pet(name="Mochi", xp=100)
        now = datetime.now(timezone.utc) + timedelta(days=1)
        simulate(pet, now)
        self.assertEqual(pet.xp, 100)


if __name__ == "__main__":
    unittest.main()
