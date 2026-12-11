"""Tests for the Pet model, its invariants, mood, and serialization."""

import unittest
from datetime import datetime, timezone

from petaverse import Pet, content
from petaverse.pet import Mood


class MoodTests(unittest.TestCase):
    def test_default_pet_is_happy(self):
        pet = Pet(name="Mochi")
        self.assertEqual(pet.mood, Mood.HAPPY)

    def test_low_energy_is_sleepy(self):
        pet = Pet(name="Mochi", energy=10)
        self.assertEqual(pet.mood, Mood.SLEEPY)

    def test_sleepy_takes_priority_over_hungry(self):
        pet = Pet(name="Mochi", energy=10, hunger=90)
        self.assertEqual(pet.mood, Mood.SLEEPY)

    def test_high_hunger_is_hungry(self):
        pet = Pet(name="Mochi", hunger=80, energy=50)
        self.assertEqual(pet.mood, Mood.HUNGRY)

    def test_low_health_is_sad(self):
        pet = Pet(name="Mochi", hunger=10, energy=50, health=20, happiness=80)
        self.assertEqual(pet.mood, Mood.SAD)

    def test_low_happiness_is_bored(self):
        pet = Pet(name="Mochi", hunger=10, energy=50, health=80, happiness=10)
        self.assertEqual(pet.mood, Mood.BORED)


class InvariantTests(unittest.TestCase):
    def test_stats_are_clamped_on_construction(self):
        pet = Pet(
            name="Mochi",
            hunger=150,
            happiness=-20,
            energy=999,
            health=-1,
        )
        self.assertEqual(pet.hunger, 100)
        self.assertEqual(pet.happiness, 0)
        self.assertEqual(pet.energy, 100)
        self.assertEqual(pet.health, 0)

    def test_clamp_can_be_called_directly(self):
        pet = Pet(name="Mochi")
        pet.hunger = -50
        pet.clamp()
        self.assertEqual(pet.hunger, 0)

    def test_name_is_stripped(self):
        pet = Pet(name="  Mochi  ")
        self.assertEqual(pet.name, "Mochi")

    def test_unicode_name_is_allowed(self):
        pet = Pet(name="こゆき")
        self.assertEqual(pet.name, "こゆき")

    def test_empty_name_is_rejected(self):
        with self.assertRaises(ValueError):
            Pet(name="   ")

    def test_overlong_name_is_rejected(self):
        with self.assertRaises(ValueError):
            Pet(name="x" * 25)

    def test_unknown_species_is_rejected(self):
        with self.assertRaises(ValueError):
            Pet(name="Mochi", species="dragon")

    def test_unknown_personality_is_rejected(self):
        with self.assertRaises(ValueError):
            Pet(name="Mochi", primary="grumpy")

    def test_secondary_cannot_equal_primary(self):
        with self.assertRaises(ValueError):
            Pet(name="Mochi", primary="lazy", secondary="lazy")


class EffectTests(unittest.TestCase):
    def test_effect_composes_primary_and_secondary(self):
        pet = Pet(name="Mochi", primary="lazy", secondary="playful")
        effect = pet.effect()
        self.assertEqual(effect.action_mods["play.happiness"], 5)
        self.assertEqual(effect.action_mods["sleep.energy"], 15)


class SerializationTests(unittest.TestCase):
    def test_round_trip(self):
        pet = Pet(
            name="Mochi",
            species="kitsune",
            primary="curious",
            secondary="playful",
            hunger=42,
        )
        restored = Pet.from_dict(pet.to_dict())
        self.assertEqual(restored.to_dict(), pet.to_dict())

    def test_from_dict_tolerates_bad_values(self):
        pet = Pet.from_dict(
            {
                "name": "Mystery",
                "species": "dragon",
                "primary": "bogus",
                "secondary": "bogus",
                "hunger": 999,
                "happiness": "not-a-number",
            }
        )
        self.assertIn(pet.species, content.SPECIES)
        self.assertIn(pet.primary, content.PERSONALITIES)
        self.assertIsNone(pet.secondary)
        self.assertEqual(pet.hunger, 100)
        self.assertEqual(pet.happiness, 70)

    def test_from_dict_with_no_data(self):
        pet = Pet.from_dict({})
        self.assertTrue(pet.name)
        self.assertIn(pet.species, content.SPECIES)
        self.assertIn(pet.primary, content.PERSONALITIES)

    def test_from_dict_parses_timestamps(self):
        stamp = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)
        pet = Pet.from_dict(
            {
                "name": "Mochi",
                "created_at": stamp.isoformat(),
                "last_updated": "not-a-date",
            }
        )
        self.assertEqual(pet.created_at, stamp)
        self.assertIsNotNone(pet.last_updated.tzinfo)

    def test_from_dict_rejects_non_dict(self):
        with self.assertRaises(ValueError):
            Pet.from_dict(["not", "a", "dict"])


class MigrationTests(unittest.TestCase):
    def test_v1_save_seeds_sick_from_health(self):
        pet = Pet.from_dict(
            {
                "name": "Sicko",
                "species": "cat",
                "primary": "curious",
                "health": 5,
            }
        )
        self.assertEqual(pet.xp, 0)
        self.assertTrue(pet.sick)
        self.assertEqual(pet.journal, [])

    def test_v1_save_healthy_stays_healthy(self):
        pet = Pet.from_dict(
            {
                "name": "Sicko",
                "species": "cat",
                "primary": "curious",
                "health": 100,
            }
        )
        self.assertFalse(pet.sick)

    def test_v2_save_round_trips(self):
        pet = Pet(
            name="Mochi",
            species="kitsune",
            primary="curious",
            secondary="playful",
            hunger=42,
            xp=7,
            sick=True,
        )
        restored = Pet.from_dict(pet.to_dict())
        self.assertEqual(restored.to_dict(), pet.to_dict())

    def test_journal_is_capped_on_load(self):
        journal = [
            {"at": f"t{i}", "kind": "k", "text": f"entry {i}"} for i in range(60)
        ]
        pet = Pet.from_dict({"name": "Mochi", "journal": journal})
        self.assertEqual(len(pet.journal), 50)
        self.assertEqual(pet.journal[0]["text"], "entry 10")
        self.assertEqual(pet.journal[-1]["text"], "entry 59")


class StatBoundaryTests(unittest.TestCase):
    def test_each_stat_clamps_at_both_ends(self):
        for stat in ("hunger", "happiness", "energy", "health"):
            for raw, expected in ((-1, 0), (0, 0), (100, 100), (101, 100)):
                with self.subTest(stat=stat, raw=raw):
                    pet = Pet(name="Mochi")
                    setattr(pet, stat, raw)
                    pet.clamp()
                    self.assertEqual(getattr(pet, stat), expected)

    def test_interactions_never_negative(self):
        pet = Pet(name="Mochi", interactions=-5)
        self.assertEqual(pet.interactions, 0)


if __name__ == "__main__":
    unittest.main()
