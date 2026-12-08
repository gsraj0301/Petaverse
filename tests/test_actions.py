"""Tests for feeding, playing, and sleeping rules."""

import unittest
from datetime import datetime, timezone

from petaverse import Pet, feed, play, sleep

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


def make_pet(**overrides):
    defaults = {"name": "Mochi", "primary": "curious"}
    defaults.update(overrides)
    return Pet(**defaults)


class FeedTests(unittest.TestCase):
    def test_feed_reduces_hunger(self):
        pet = make_pet(hunger=50)
        result = feed(pet)
        self.assertTrue(result.success)
        self.assertEqual(pet.hunger, 25)
        self.assertEqual(pet.happiness, 75)

    def test_feed_while_full_is_rejected(self):
        pet = make_pet(hunger=0)
        before = (pet.hunger, pet.happiness)
        result = feed(pet)
        self.assertFalse(result.success)
        self.assertEqual((pet.hunger, pet.happiness), before)

    def test_foodie_gains_extra_happiness(self):
        pet = make_pet(primary="foodie", hunger=50, happiness=50)
        feed(pet)
        self.assertEqual(pet.hunger, 25)
        self.assertEqual(pet.happiness, 60)

    def test_hunger_never_goes_below_zero(self):
        pet = make_pet(hunger=10)
        feed(pet)
        self.assertEqual(pet.hunger, 0)


class PlayTests(unittest.TestCase):
    def test_play_updates_all_stats_and_time(self):
        pet = make_pet(happiness=50, energy=50, hunger=20)
        result = play(pet, now=NOW)
        self.assertTrue(result.success)
        self.assertEqual(pet.happiness, 70)
        self.assertEqual(pet.energy, 35)
        self.assertEqual(pet.hunger, 30)
        self.assertEqual(pet.last_updated, NOW)
        self.assertEqual(pet.interactions, 1)

    def test_play_when_too_tired_is_rejected(self):
        pet = make_pet(energy=10)
        result = play(pet)
        self.assertFalse(result.success)
        self.assertEqual(pet.energy, 10)
        self.assertEqual(pet.interactions, 0)

    def test_playful_gains_more_happiness(self):
        pet = make_pet(primary="playful", happiness=50, energy=50)
        play(pet)
        self.assertEqual(pet.happiness, 80)

    def test_energetic_spends_less_energy(self):
        pet = make_pet(primary="energetic", happiness=50, energy=50)
        play(pet)
        self.assertEqual(pet.energy, 40)

    def test_secondary_personality_applies_at_half_strength(self):
        pet = make_pet(primary="lazy", secondary="playful", happiness=50, energy=60)
        play(pet)
        self.assertEqual(pet.happiness, 75)

    def test_shy_penalty_while_warming_up(self):
        pet = make_pet(primary="shy", interactions=0, happiness=50, energy=50)
        play(pet)
        self.assertEqual(pet.happiness, 65)

    def test_shy_penalty_fades_after_warmup(self):
        pet = make_pet(primary="shy", interactions=5, happiness=50, energy=50)
        play(pet)
        self.assertEqual(pet.happiness, 70)


class SleepTests(unittest.TestCase):
    def test_sleep_restores_energy(self):
        pet = make_pet(energy=40)
        result = sleep(pet)
        self.assertTrue(result.success)
        self.assertEqual(pet.energy, 80)

    def test_sleep_when_full_is_rejected(self):
        pet = make_pet(energy=100)
        result = sleep(pet)
        self.assertFalse(result.success)
        self.assertEqual(pet.energy, 100)

    def test_lazy_gains_extra_energy(self):
        pet = make_pet(primary="lazy", energy=40)
        sleep(pet)
        self.assertEqual(pet.energy, 95)

    def test_energy_never_exceeds_max(self):
        pet = make_pet(energy=90)
        sleep(pet)
        self.assertEqual(pet.energy, 100)


if __name__ == "__main__":
    unittest.main()
