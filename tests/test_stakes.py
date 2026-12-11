"""Tests for sickness hysteresis, condition, and the rest action."""

import unittest

from petaverse import Pet
from petaverse.actions import (
    REST_MAX_HUNGER,
    REST_XP,
    SICK_HAPPINESS_FACTOR,
    SICK_PLAY_EXTRA_COST,
    feed,
    play,
    rest,
    sleep,
)
from petaverse.pet import SICK_ENTER, SICK_RECOVER, UNWELL_THRESHOLD, _next_sick


class HysteresisTests(unittest.TestCase):
    def test_next_sick_truth_table(self):
        self.assertTrue(_next_sick(False, SICK_ENTER - 1))
        self.assertFalse(_next_sick(False, SICK_ENTER))
        self.assertTrue(_next_sick(True, SICK_RECOVER))
        self.assertFalse(_next_sick(True, SICK_RECOVER + 1))

    def test_no_flicker_in_band(self):
        sick = False
        for health in (41, 40, 39, 40, 41):
            sick = _next_sick(sick, health)
        self.assertFalse(sick)

    def test_clamp_applies_transition(self):
        pet = Pet(name="Mochi", sick=False, health=5)
        pet.clamp()
        self.assertTrue(pet.sick)

        pet = Pet(name="Mochi", sick=True, health=50)
        pet.clamp()
        self.assertFalse(pet.sick)


class ConditionTests(unittest.TestCase):
    def test_condition_bands(self):
        pet = Pet(name="Mochi", sick=True, health=10)
        self.assertEqual(pet.condition, "sick")

        pet = Pet(name="Mochi", sick=False, health=20)
        self.assertEqual(pet.condition, "unwell")

        pet = Pet(name="Mochi", sick=False, health=50)
        self.assertEqual(pet.condition, "healthy")


class RestTests(unittest.TestCase):
    def test_rest_refuses_when_too_hungry(self):
        pet = Pet(name="Mochi", hunger=REST_MAX_HUNGER + 1)
        self.assertFalse(rest(pet).success)
        self.assertEqual(pet.xp, 0)

    def test_rest_recovers_health(self):
        pet = Pet(name="Mochi", health=20, energy=50, hunger=30)
        result = rest(pet)
        self.assertTrue(result.success)
        self.assertEqual(pet.health, min(100, 20 + 10))
        self.assertEqual(pet.energy, min(100, 50 + 5))
        self.assertEqual(pet.hunger, 32)
        self.assertEqual(pet.xp, REST_XP)

    def test_rest_clamps_stats(self):
        pet = Pet(name="Mochi", health=95, energy=98, hunger=30)
        rest(pet)
        self.assertEqual(pet.health, 100)
        self.assertEqual(pet.energy, 100)
        self.assertEqual(pet.hunger, 32)


class SickEffectsTests(unittest.TestCase):
    def _sick_pet(self, **overrides):
        data = dict(name="Mochi", hunger=50, happiness=50, interactions=10, sick=True, health=10)
        data.update(overrides)
        return Pet(**data)

    def test_sick_halves_feed_happiness(self):
        healthy = Pet(name="Mochi", hunger=50, happiness=50, interactions=10)
        sick = self._sick_pet()
        feed(healthy)
        feed(sick)
        self.assertEqual(healthy.happiness, 55)
        self.assertEqual(sick.happiness, 52)

    def test_sick_pets_cannot_play(self):
        healthy = Pet(name="Mochi", energy=60, hunger=30)
        sick = self._sick_pet(energy=60, hunger=30)
        self.assertTrue(play(healthy).success)
        self.assertEqual(healthy.energy, 45)
        self.assertFalse(play(sick).success)
        self.assertEqual(sick.energy, 60)

    def test_health_stays_non_negative(self):
        pet = Pet(name="Mochi", health=0, hunger=30, happiness=0, sick=True)
        feed(pet)
        play(pet)  # sick pets cannot play
        self.assertEqual(pet.health, 0)
        rest(pet)
        self.assertGreater(pet.health, 0)


if __name__ == "__main__":
    unittest.main()
