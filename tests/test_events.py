"""Tests for random events and species behaviour hooks."""

import random
import unittest

from petaverse import Pet, content
from petaverse import events


class EventTableTests(unittest.TestCase):
    def test_event_keys_are_unique(self):
        keys = [event.key for event in events.EVENTS]
        self.assertEqual(len(keys), len(set(keys)))

    def test_table_has_a_meaningful_size(self):
        self.assertGreaterEqual(len(events.EVENTS), 30)
        self.assertLessEqual(len(events.EVENTS), 40)

    def test_weights_are_always_positive(self):
        pet = Pet(name="Mochi")
        for _, weight in events.weighted_events(pet):
            self.assertGreater(weight, 0)

    def test_every_event_has_a_message_and_positive_weight(self):
        for event in events.EVENTS:
            with self.subTest(event=event.key):
                self.assertEqual(event.key, event.key.strip())
                self.assertTrue(event.message.strip())
                self.assertGreater(event.weight, 0)

    def test_event_conditions_only_reference_known_stats(self):
        for event in events.EVENTS:
            for stat in (*event.min_stats, *event.max_stats):
                with self.subTest(event=event.key, stat=stat):
                    self.assertIn(stat, content.STATS)

    def test_event_conditions_are_within_stat_range(self):
        for event in events.EVENTS:
            for stat, minimum in event.min_stats.items():
                with self.subTest(event=event.key, stat=stat):
                    self.assertGreaterEqual(minimum, 0)
                    self.assertLessEqual(minimum, 100)
            for stat, maximum in event.max_stats.items():
                with self.subTest(event=event.key, stat=stat):
                    self.assertGreaterEqual(maximum, 0)
                    self.assertLessEqual(maximum, 100)

    def test_event_deltas_are_small_and_bounded(self):
        for event in events.EVENTS:
            for stat, delta in event.deltas.items():
                with self.subTest(event=event.key, stat=stat):
                    self.assertLessEqual(abs(delta), 5)

    def test_ambient_events_are_always_eligible(self):
        ambient = next(event for event in events.EVENTS if event.key == "idle_look")
        for pet in (
            Pet(name="Mochi", hunger=0, happiness=0, energy=0, health=0),
            Pet(name="Mochi", hunger=100, happiness=100, energy=100, health=100),
        ):
            with self.subTest(pet=pet.to_dict()["hunger"]):
                self.assertTrue(ambient.eligible(pet))

    def test_species_hook_boosts_its_event(self):
        cat = Pet(name="Mochi", species="cat")
        dog = Pet(name="Mochi", species="dog")
        cat_weights = {e.key: w for e, w in events.weighted_events(cat)}
        dog_weights = {e.key: w for e, w in events.weighted_events(dog)}
        self.assertGreater(cat_weights["aloof"], dog_weights["aloof"])
        self.assertGreater(cat_weights["stare_contest"], dog_weights["stare_contest"])

    def test_species_event_biases_boost_new_events(self):
        parrot = Pet(name="Mochi", species="parrot")
        cat = Pet(name="Mochi", species="cat")
        parrot_weights = {e.key: w for e, w in events.weighted_events(parrot)}
        cat_weights = {e.key: w for e, w in events.weighted_events(cat)}
        self.assertGreater(parrot_weights["sing_song"], cat_weights["sing_song"])

    def test_flag_boosts_its_event(self):
        curious = Pet(name="Mochi", primary="curious")
        playful = Pet(name="Mochi", primary="playful")
        shy = Pet(name="Mochi", primary="shy")
        curious_weights = {e.key: w for e, w in events.weighted_events(curious)}
        playful_weights = {e.key: w for e, w in events.weighted_events(playful)}
        shy_weights = {e.key: w for e, w in events.weighted_events(shy)}
        self.assertGreater(curious_weights["discovery"], shy_weights["discovery"])
        self.assertGreater(playful_weights["cricket_chase"], shy_weights["cricket_chase"])


class EligibilityTests(unittest.TestCase):
    def test_low_energy_unlocks_rest_events(self):
        rested = Pet(name="Mochi", energy=100)
        tired = Pet(name="Mochi", energy=40)
        self.assertNotIn("sunbeam_nap", {e.key for e, _ in events.weighted_events(rested)})
        self.assertIn("sunbeam_nap", {e.key for e, _ in events.weighted_events(tired)})

    def test_hunger_conditions_are_respected(self):
        full = Pet(name="Mochi", hunger=20)
        hungry = Pet(name="Mochi", hunger=60)
        self.assertNotIn("snack_beg", {e.key for e, _ in events.weighted_events(full)})
        self.assertIn("snack_beg", {e.key for e, _ in events.weighted_events(hungry)})

    def test_health_condition_is_respected(self):
        healthy = Pet(name="Mochi", health=100)
        recovering = Pet(name="Mochi", health=50)
        self.assertNotIn("health_rest", {e.key for e, _ in events.weighted_events(healthy)})
        self.assertIn("health_rest", {e.key for e, _ in events.weighted_events(recovering)})

    def test_pick_event_never_returns_an_ineligible_event(self):
        pet = Pet(name="Mochi", hunger=100, happiness=100, energy=100, health=100)
        rng = random.Random(5)
        for _ in range(50):
            event = events.pick_event(pet, rng)
            self.assertTrue(event.eligible(pet), event.key)

    def test_weighted_events_are_never_empty(self):
        for pet in (
            Pet(name="Mochi", hunger=0, happiness=0, energy=0, health=0),
            Pet(name="Mochi", hunger=100, happiness=100, energy=100, health=100),
        ):
            with self.subTest(pet=pet.to_dict()["hunger"]):
                self.assertTrue(events.weighted_events(pet))


class PickEventTests(unittest.TestCase):
    def test_pick_is_deterministic_for_a_seed(self):
        pet = Pet(name="Mochi", species="kitsune", primary="mischievous")
        first = events.pick_event(pet, random.Random(42)).key
        second = events.pick_event(pet, random.Random(42)).key
        self.assertEqual(first, second)

    def test_pick_returns_an_event(self):
        pet = Pet(name="Mochi")
        self.assertIsInstance(events.pick_event(pet, random.Random(1)), events.Event)


class ApplyEventTests(unittest.TestCase):
    def test_deltas_apply_and_clamp(self):
        pet = Pet(name="Mochi", hunger=50)
        event = events.Event("boom", "{name} eats everything.", {"hunger": 100})
        message = events.apply_event(pet, event)
        self.assertEqual(pet.hunger, 100)
        self.assertEqual(message, "Mochi eats everything.")

    def test_unknown_stat_is_ignored(self):
        pet = Pet(name="Mochi")
        event = events.Event("weird", "{name} glows.", {"charisma": 100})
        events.apply_event(pet, event)
        self.assertFalse(hasattr(pet, "charisma"))


class GreetingTests(unittest.TestCase):
    def test_dog_greets_on_return(self):
        pet = Pet(name="Mochi", species="dog", happiness=50)
        message = events.greeting_on_return(pet)
        self.assertIsNotNone(message)
        self.assertEqual(pet.happiness, 55)

    def test_cat_does_not_greet_on_return(self):
        pet = Pet(name="Mochi", species="cat", happiness=50)
        self.assertIsNone(events.greeting_on_return(pet))
        self.assertEqual(pet.happiness, 50)


class EventContentTests(unittest.TestCase):
    def test_event_deltas_only_touch_known_stats(self):
        for event in events.EVENTS:
            for stat in event.deltas:
                with self.subTest(event=event.key, stat=stat):
                    self.assertIn(stat, content.STATS)

    def test_messages_format_with_a_name(self):
        pet = Pet(name="Mochi")
        for event in events.EVENTS:
            with self.subTest(event=event.key):
                self.assertIn("Mochi", events.apply_event(pet, event))

    def test_seeded_rng_reproduces_the_same_sequence(self):
        pet = Pet(name="Mochi", species="cat", primary="curious")

        def sequence(seed):
            rng = random.Random(seed)
            return [events.pick_event(pet, rng).key for _ in range(5)]

        self.assertEqual(sequence(9), sequence(9))


if __name__ == "__main__":
    unittest.main()
