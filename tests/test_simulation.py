"""Tests for offline time simulation."""

import unittest
from datetime import datetime, timedelta, timezone

from petaverse import Pet, simulate
from petaverse import simulation

BASE = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


def pet_at(**overrides):
    overrides.setdefault("name", "Mochi")
    pet = Pet(**overrides)
    pet.last_updated = BASE
    return pet


class SimulationTests(unittest.TestCase):
    def test_no_time_passed(self):
        pet = pet_at(hunger=30, happiness=70, energy=70)
        result = simulate(pet, BASE)
        self.assertEqual((pet.hunger, pet.happiness, pet.energy), (30, 70, 70))
        self.assertEqual(result.elapsed_hours, 0)
        self.assertFalse(result.clock_moved_back)
        self.assertEqual(pet.last_updated, BASE)
        self.assertEqual(result.messages, ())

    def test_basic_decay_over_hours(self):
        pet = pet_at(hunger=30, happiness=70, energy=70)
        result = simulate(pet, BASE + timedelta(hours=5))
        self.assertEqual(pet.hunger, 50)
        self.assertEqual(pet.happiness, 55)
        self.assertEqual(pet.energy, 60)
        self.assertEqual(result.elapsed_hours, 5)
        self.assertTrue(result.messages)

    def test_foodie_gets_hungry_faster(self):
        pet = pet_at(primary="foodie", hunger=30)
        simulate(pet, BASE + timedelta(hours=5))
        self.assertEqual(pet.hunger, 60)

    def test_lazy_loses_less_energy(self):
        pet = pet_at(primary="lazy", energy=70)
        simulate(pet, BASE + timedelta(hours=5))
        self.assertEqual(pet.energy, 63)

    def test_secondary_decay_is_softened(self):
        pet = pet_at(primary="curious", secondary="foodie", hunger=30)
        simulate(pet, BASE + timedelta(hours=10))
        self.assertEqual(pet.hunger, 80)  # 30 + 4 * 1.25 * 10

    def test_clock_moving_backwards_is_safe(self):
        pet = pet_at(hunger=30)
        result = simulate(pet, BASE - timedelta(hours=3))
        self.assertEqual(pet.hunger, 30)
        self.assertTrue(result.clock_moved_back)
        self.assertEqual(result.elapsed_hours, 0)
        self.assertEqual(pet.last_updated, BASE - timedelta(hours=3))
        self.assertTrue(result.messages)

    def test_long_absence_is_capped(self):
        pet = pet_at(hunger=30)
        result = simulate(pet, BASE + timedelta(hours=1000))
        self.assertEqual(result.elapsed_hours, simulation.MAX_OFFLINE_HOURS)
        self.assertEqual(pet.hunger, 100)
        self.assertEqual(pet.happiness, 0)
        self.assertEqual(pet.energy, 0)
        self.assertEqual(pet.health, 0)

    def test_health_recovers_when_well_cared_for(self):
        pet = pet_at(hunger=10, happiness=80, health=50)
        simulate(pet, BASE + timedelta(hours=5))
        self.assertGreater(pet.health, 50)

    def test_health_drops_with_neglect(self):
        pet = pet_at(hunger=95, happiness=80, health=50)
        simulate(pet, BASE + timedelta(hours=5))
        self.assertLess(pet.health, 50)

    def test_last_updated_moves_to_now(self):
        pet = pet_at()
        later = BASE + timedelta(hours=2)
        simulate(pet, later)
        self.assertEqual(pet.last_updated, later)

    def test_naive_now_is_treated_as_utc(self):
        pet = pet_at()
        naive = datetime(2026, 12, 8, 17, 0)
        result = simulate(pet, naive)
        self.assertEqual(result.elapsed_hours, 5)

    def test_time_flows_normally_after_a_rollback(self):
        pet = pet_at(hunger=30)
        simulate(pet, BASE - timedelta(hours=2))
        result = simulate(pet, BASE + timedelta(hours=3))
        self.assertEqual(result.elapsed_hours, 5)
        self.assertEqual(pet.hunger, 50)

    def test_long_inactivity_is_capped_and_deterministic(self):
        first = pet_at(hunger=30, happiness=70, energy=70, health=100)
        second = pet_at(hunger=30, happiness=70, energy=70, health=100)
        a = simulate(first, BASE + timedelta(days=30))
        b = simulate(second, BASE + timedelta(days=60))
        self.assertEqual(a.elapsed_hours, b.elapsed_hours)
        self.assertEqual(
            (first.hunger, first.happiness, first.energy, first.health),
            (second.hunger, second.happiness, second.energy, second.health),
        )


if __name__ == "__main__":
    unittest.main()
