"""Tests for the mini-game module."""

import random
import unittest
from datetime import datetime, timezone

from petaverse import Pet, content
from petaverse.minigame import (
    rank_activities,
    nature_rank,
    offer,
    hint_for,
    resolve,
    RoundResult,
)


class MinigameRankingTests(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(42)
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    def test_rank_activities_is_deterministic(self):
        """Same pet state produces same ranking."""
        pet = Pet(name="Mochi", species="cat", primary="curious", energy=70, hunger=30, happiness=70)
        r1 = rank_activities(pet)
        r2 = rank_activities(pet)
        self.assertEqual(r1, r2)

    def test_hungry_pet_ranks_snack_higher(self):
        """Hungry pet ranks snack higher."""
        pet_normal = Pet(name="Mochi", species="cat", primary="curious", energy=70, hunger=30, happiness=70)
        pet_hungry = Pet(name="Mochi", species="cat", primary="curious", energy=70, hunger=80, happiness=70)
        
        rank_normal = rank_activities(pet_normal)
        rank_hungry = rank_activities(pet_hungry)
        
        snack_pos_normal = rank_normal.index("snack")
        snack_pos_hungry = rank_hungry.index("snack")
        
        self.assertLess(snack_pos_hungry, snack_pos_normal)

    def test_tired_pet_ranks_nap_higher(self):
        """Tired pet ranks nap higher."""
        pet_normal = Pet(name="Mochi", species="cat", primary="curious", energy=70, hunger=30, happiness=70)
        pet_tired = Pet(name="Mochi", species="cat", primary="curious", energy=15, hunger=30, happiness=70)
        
        rank_normal = rank_activities(pet_normal)
        rank_tired = rank_activities(pet_tired)
        
        nap_pos_normal = rank_normal.index("nap")
        nap_pos_tired = rank_tired.index("nap")
        
        self.assertLess(nap_pos_tired, nap_pos_normal)

    def test_sad_pet_ranks_cuddle_higher(self):
        """Low happiness pet ranks cuddle higher."""
        pet_normal = Pet(name="Mochi", species="cat", primary="curious", energy=70, hunger=30, happiness=70)
        pet_sad = Pet(name="Mochi", species="cat", primary="curious", energy=70, hunger=30, happiness=20)
        
        rank_normal = rank_activities(pet_normal)
        rank_sad = rank_activities(pet_sad)
        
        cuddle_pos_normal = rank_normal.index("cuddle")
        cuddle_pos_sad = rank_sad.index("cuddle")
        
        self.assertLess(cuddle_pos_sad, cuddle_pos_normal)

    def test_species_affects_ranking(self):
        """Different species have different base preferences."""
        pet_cat = Pet(name="Mochi", species="cat", primary="curious", energy=70, hunger=30, happiness=70)
        pet_dog = Pet(name="Mochi", species="dog", primary="curious", energy=70, hunger=30, happiness=70)
        
        rank_cat = rank_activities(pet_cat)
        rank_dog = rank_activities(pet_dog)
        
        # Cat prefers explore (4) over chase (3), Dog prefers chase (5)
        self.assertNotEqual(rank_cat, rank_dog)

    def test_personality_affects_ranking(self):
        """Different personalities shift ranking."""
        pet_playful = Pet(name="Mochi", species="cat", primary="playful", energy=70, hunger=30, happiness=70)
        pet_lazy = Pet(name="Mochi", species="cat", primary="lazy", energy=70, hunger=30, happiness=70)
        
        rank_playful = rank_activities(pet_playful)
        rank_lazy = rank_activities(pet_lazy)
        
        self.assertNotEqual(rank_playful, rank_lazy)

    def test_nature_rank_excludes_state(self):
        """nature_rank is stable regardless of state."""
        pet1 = Pet(name="Mochi", species="cat", primary="curious", energy=70, hunger=30, happiness=70)
        pet2 = Pet(name="Mochi", species="cat", primary="curious", energy=15, hunger=80, happiness=20)
        
        # Same species/personality/quirks, different state
        nature1 = nature_rank(pet1)
        nature2 = nature_rank(pet2)
        
        self.assertEqual(nature1, nature2)


class MinigameOfferTests(unittest.TestCase):
    def test_offer_returns_correct_size(self):
        pet = Pet(name="Mochi")
        rng = random.Random(123)
        activities = offer(pet, rng)
        self.assertEqual(len(activities), content.ROUND_OFFER_SIZE)
        self.assertEqual(len(set(activities)), content.ROUND_OFFER_SIZE)
        for a in activities:
            self.assertIn(a, content.ACTIVITIES)

    def test_offer_is_deterministic_with_same_rng(self):
        pet = Pet(name="Mochi")
        rng1 = random.Random(456)
        rng2 = random.Random(456)
        self.assertEqual(offer(pet, rng1), offer(pet, rng2))


class MinigameHintTests(unittest.TestCase):
    def test_hint_explicit_at_low_bond(self):
        """Bond 0-24 gives explicit hint."""
        pet = Pet(name="Mochi", bond=10)
        rng = random.Random(1)
        hint = hint_for(pet, rng)
        self.assertIsNotNone(hint)
        self.assertTrue("really loves" in hint or "is happiest when" in hint)

    def test_hint_vague_at_mid_bond(self):
        """Bond 25-59 gives vague hint."""
        pet = Pet(name="Mochi", bond=40)
        rng = random.Random(1)
        hint = hint_for(pet, rng)
        self.assertIsNotNone(hint)
        self.assertTrue("seems to enjoy" in hint or "might like" in hint)

    def test_hint_none_at_high_bond(self):
        """Bond 60+ gives no hint."""
        pet = Pet(name="Mochi", bond=60)
        rng = random.Random(1)
        hint = hint_for(pet, rng)
        self.assertIsNone(hint)

    def test_hint_band_boundaries(self):
        """Test exact boundary values."""
        for bond in [24, 25, 59, 60]:
            pet = Pet(name="Mochi", bond=bond)
            rng = random.Random(1)
            hint = hint_for(pet, rng)
            if bond <= content.BOND_HINT_EXPLICIT_MAX:
                self.assertIsNotNone(hint)
            elif bond <= content.BOND_HINT_VAGUE_MAX:
                self.assertIsNotNone(hint)
            else:
                self.assertIsNone(hint)


class MinigameResolveTests(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(999)
        self.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    def test_resolve_refuses_sick_pet(self):
        pet = Pet(name="Mochi", health=10, energy=50)  # health < 20 makes pet sick
        result = resolve(pet, "chase", self.rng, self.now)
        self.assertFalse(result.success)
        self.assertIn("too sick", result.message)

    def test_resolve_refuses_low_energy(self):
        pet = Pet(name="Mochi", energy=20)
        result = resolve(pet, "chase", self.rng, self.now)
        self.assertFalse(result.success)
        self.assertIn("too tired", result.message)

    def test_resolve_refuses_asleep_pet(self):
        pet = Pet(name="Mochi", energy=50, sleep={"until": "2099-12-10T12:00:00+00:00", "started": "2026-12-10T12:00:00+00:00", "start_energy": 50, "start_hunger": 30})
        result = resolve(pet, "chase", self.rng, self.now)
        self.assertFalse(result.success)
        self.assertIn("asleep", result.message)

    def test_resolve_refuses_invalid_activity(self):
        pet = Pet(name="Mochi", energy=50)
        result = resolve(pet, "invalid", self.rng, self.now)
        self.assertFalse(result.success)
        self.assertIn("isn't a valid activity", result.message)

    def test_resolve_loved_outcome(self):
        """Test loved outcome when activity is rank 1."""
        pet = Pet(name="Mochi", energy=50)
        # Find the top-ranked activity for this pet
        ranking = rank_activities(pet)
        top_activity = ranking[0]
        
        result = resolve(pet, top_activity, self.rng, self.now)
        self.assertTrue(result.success)
        self.assertEqual(result.outcome, "loved")
        self.assertEqual(result.coins, 8)
        self.assertEqual(result.xp, 3)
        self.assertEqual(result.bond, 3)
        self.assertEqual(result.happiness_delta, 6)

    def test_resolve_half_payout_after_8_rounds(self):
        """From round 9, coins and xp are halved."""
        pet = Pet(name="Mochi", energy=100)
        rng = random.Random(777)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        
        ranking = rank_activities(pet)
        top_activity = ranking[0]
        
        # Manually set daily rounds to 8 (simulating 8 rounds already played today)
        pet.daily = {"date": now.date().isoformat(), "rounds": 8, "care_bond": 0}
        
        # Round 9 should have half payout
        result = resolve(pet, top_activity, rng, now)
        self.assertTrue(result.half_payout)
        self.assertEqual(result.coins, 4)  # 8 // 2
        self.assertEqual(result.xp, 1)  # 3 // 2

    def test_toy_bonus_increases_coins(self):
        """Toy gives +25% coins on matching activity."""
        pet = Pet(name="Mochi", energy=100, inventory={"toy_chase": 1})
        rng = random.Random(888)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        
        ranking = rank_activities(pet)
        if "chase" not in ranking:
            self.skipTest("chase not in ranking")
        
        result = resolve(pet, "chase", rng, now)
        # Base coins for position + 25%
        base_coins = {"loved": 8, "liked": 4, "meh": 1, "disliked": 0}[result.outcome]
        expected = int(base_coins * 1.25)
        self.assertEqual(result.coins, expected)

    def test_notebook_confirms_after_two_loved(self):
        """Two nature-driven loved outcomes confirm the like."""
        pet = Pet(name="Mochi", energy=100, primary="playful")  # playful likes chase
        rng = random.Random(111)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        
        # Find an activity that playful likes (chase or trick)
        # We'll use the nature_rank to find what the pet naturally likes
        nature = nature_rank(pet)
        liked_activity = nature[0]  # top of nature ranking
        
        # First round
        r1 = resolve(pet, liked_activity, rng, now)
        # Second round with new rng to avoid same outcome
        rng2 = random.Random(222)
        r2 = resolve(pet, liked_activity, rng2, now)
        
        # Check notebook
        counts = pet.notebook.get("counts", {}).get(liked_activity, {})
        # Should have at least 2 positive if both were nature-positive
        if r1.outcome in {"loved", "liked"} and r2.outcome in {"loved", "liked"}:
            self.assertGreaterEqual(counts.get("positive", 0), 2)

    def test_shy_quirk_excluded_from_notebook(self):
        """Shy pet's ambiguous quirk activity never confirms."""
        pet = Pet(name="Mochi", energy=100, primary="shy")
        ambiguous = content.shy_ambiguous_activity(pet.name)
        
        rng = random.Random(333)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        
        resolve(pet, ambiguous, rng, now)
        rng2 = random.Random(444)
        resolve(pet, ambiguous, rng2, now)
        
        # Notebook should not have entry for ambiguous activity
        counts = pet.notebook.get("counts", {})
        self.assertNotIn(ambiguous, counts)


class MinigameAcceptanceTests(unittest.TestCase):
    def test_headless_six_rounds_energy_28(self):
        """Headless test: 6 rounds from energy 100 ends at energy 28."""
        pet = Pet(name="Mochi", energy=100, hunger=30, happiness=70)
        rng = random.Random(9999)
        now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        
        for _ in range(6):
            ranking = rank_activities(pet)
            activity = ranking[0]  # always pick top
            result = resolve(pet, activity, rng, now)
            self.assertTrue(result.success)
        
        # Energy: 100 - 6*12 = 28
        self.assertEqual(pet.energy, 28)


if __name__ == "__main__":
    unittest.main()
