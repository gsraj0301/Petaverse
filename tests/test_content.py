"""Tests for the static content registries and personality composition."""

import unittest
from pathlib import Path

from petaverse import content
from petaverse.pet import Mood


class RegistryTests(unittest.TestCase):
    def test_exactly_four_species(self):
        self.assertEqual(len(content.SPECIES), 4)
        self.assertEqual(
            set(content.SPECIES), {"cat", "dog", "parrot", "kitsune"}
        )

    def test_exactly_ten_personalities(self):
        self.assertEqual(len(content.PERSONALITIES), 10)
        self.assertEqual(
            {p.value for p in content.Personality}, set(content.PERSONALITIES)
        )

    def test_profile_keys_match_registry_keys(self):
        for key, profile in content.SPECIES.items():
            self.assertEqual(profile.key, key)
        for key, profile in content.PERSONALITIES.items():
            self.assertEqual(profile.key, key)

    def test_every_species_has_a_face_for_every_mood(self):
        moods = {mood.value for mood in Mood}
        for key, profile in content.SPECIES.items():
            self.assertEqual(set(profile.faces), moods, msg=key)

    def test_species_hooks_are_strings(self):
        for profile in content.SPECIES.values():
            for hook in profile.hooks:
                self.assertIsInstance(hook, str)


class ComposeTests(unittest.TestCase):
    def test_primary_applies_at_full_strength(self):
        effect = content.compose("playful")
        self.assertEqual(effect.action_mods["play.happiness"], 10)
        self.assertIn("asks_play", effect.flags)

    def test_secondary_applies_at_half_strength(self):
        effect = content.compose("lazy", "playful")
        self.assertEqual(effect.action_mods["play.happiness"], 5)

    def test_same_secondary_is_ignored(self):
        effect = content.compose("playful", "playful")
        self.assertEqual(effect.action_mods["play.happiness"], 10)

    def test_secondary_decay_is_softened(self):
        effect = content.compose("playful", "foodie")
        self.assertAlmostEqual(effect.decay_mults["hunger"], 1.25)

    def test_primary_only_contributes_active_flags(self):
        effect = content.compose("lazy", "playful")
        self.assertIn("sleeps_more", effect.flags)
        self.assertNotIn("asks_play", effect.flags)

    def test_secondary_passive_flags_are_unioned(self):
        effect = content.compose("playful", "lazy")
        self.assertIn("asks_play", effect.flags)
        self.assertIn("sleeps_more", effect.flags)

    def test_unknown_personality_raises(self):
        with self.assertRaises(KeyError):
            content.compose("not-a-trait")

    def test_action_mods_are_capped(self):
        effect = content.compose("playful", "affectionate")
        for value in effect.action_mods.values():
            self.assertLessEqual(value, content.MAX_ACTION_MOD)


KNOWN_FLAGS = set().union(
    *(profile.flags for profile in content.PERSONALITIES.values())
)
ALLOWED_HOOKS = {
    "aloof",
    "curious_events",
    "return_greeting",
    "playful_events",
    "mimic",
    "chatty_events",
    "trick",
    "mysterious_events",
}


class PairCompositionTests(unittest.TestCase):
    def test_every_primary_secondary_pair_composes_safely(self):
        keys = list(content.PERSONALITIES)
        for primary in keys:
            for secondary in [None, *keys]:
                with self.subTest(primary=primary, secondary=secondary):
                    effect = content.compose(primary, secondary)
                    for value in effect.action_mods.values():
                        self.assertLessEqual(abs(value), content.MAX_ACTION_MOD)
                    for value in effect.decay_mults.values():
                        self.assertGreaterEqual(value, content.DECAY_MULT_MIN)
                        self.assertLessEqual(value, content.DECAY_MULT_MAX)
                    self.assertLessEqual(effect.flags, KNOWN_FLAGS)

    def test_secondary_action_mods_are_exactly_half(self):
        keys = list(content.PERSONALITIES)
        for primary in keys:
            for secondary in keys:
                if primary == secondary:
                    continue
                primary_mods = content.PERSONALITIES[primary].action_mods
                secondary_mods = content.PERSONALITIES[secondary].action_mods
                effect = content.compose(primary, secondary)
                for key, value in secondary_mods.items():
                    with self.subTest(primary=primary, secondary=secondary, key=key):
                        total = primary_mods.get(key, 0) + value * 0.5
                        expected = max(
                            -content.MAX_ACTION_MOD,
                            min(content.MAX_ACTION_MOD, int(round(total))),
                        )
                        self.assertEqual(effect.action_mods.get(key, 0), expected)


class SpeciesIntegrityTests(unittest.TestCase):
    def test_every_species_profile_is_complete(self):
        moods = {mood.value for mood in Mood}
        for key, profile in content.SPECIES.items():
            with self.subTest(species=key):
                self.assertEqual(profile.key, key)
                self.assertTrue(profile.label)
                self.assertEqual(set(profile.faces), moods)
                self.assertTrue(profile.movements)
                self.assertTrue(profile.flavor)
                self.assertTrue(profile.hooks)
                self.assertLessEqual(profile.hooks, ALLOWED_HOOKS)


class IpGuardTests(unittest.TestCase):
    def test_registry_has_exactly_the_four_original_species(self):
        self.assertEqual(set(content.SPECIES), {"cat", "dog", "parrot", "kitsune"})
        labels = {profile.label for profile in content.SPECIES.values()}
        self.assertEqual(labels, {"Cat", "Dog", "Parrot", "Kitsune"})

    def test_content_source_contains_no_franchise_names(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "petaverse"
            / "content.py"
        ).read_text(encoding="utf-8").lower()
        for term in ("pikachu", "chopper", "pokemon", "pokémon", "one piece", "onepiece"):
            with self.subTest(term=term):
                self.assertNotIn(term, source)


if __name__ == "__main__":
    unittest.main()
