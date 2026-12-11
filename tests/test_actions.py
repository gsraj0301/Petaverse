"""Tests for feeding, playing, sleeping, resting, and the mini-game."""

import unittest
from datetime import datetime, timedelta, timezone

from petaverse import Pet
from petaverse.actions import (
    feed,
    play,
    rest,
    sleep,
    refresh_sleep,
    wake,
)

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
    def test_sleep_starts_timed_sleep_without_instant_heal(self):
        pet = make_pet(energy=40)
        result = sleep(pet, now=NOW)
        self.assertTrue(result.success)
        self.assertEqual(pet.energy, 40)  # no instant change
        self.assertIsNotNone(pet.sleep["until"])
        self.assertEqual(pet.sleep["started"], NOW.isoformat())
        self.assertEqual(pet.sleep["start_energy"], 40)

    def test_sleep_when_full_is_rejected(self):
        pet = make_pet(energy=100)
        result = sleep(pet)
        self.assertFalse(result.success)
        self.assertEqual(pet.energy, 100)
        self.assertIsNone(pet.sleep["until"])

    def test_sleep_while_already_asleep_is_rejected(self):
        pet = make_pet(energy=40)
        sleep(pet, now=NOW)
        later = NOW + timedelta(minutes=10)
        result = sleep(pet, now=later)
        self.assertFalse(result.success)
        self.assertIsNotNone(pet.sleep["until"])

    def test_sleep_duration_matches_formula(self):
        pet = make_pet(energy=50)
        sleep(pet, now=NOW)
        until = datetime.fromisoformat(pet.sleep["until"])
        started = datetime.fromisoformat(pet.sleep["started"])
        delta_min = (until - started).total_seconds() / 60
        self.assertAlmostEqual(delta_min, 50.0)  # 0.02 * (100-50)^2

    def test_sleep_duration_at_zero_energy_is_capped(self):
        pet = make_pet(energy=0)
        sleep(pet, now=NOW)
        until = datetime.fromisoformat(pet.sleep["until"])
        started = datetime.fromisoformat(pet.sleep["started"])
        delta_min = (until - started).total_seconds() / 60
        self.assertAlmostEqual(delta_min, 180.0)

    def test_sleep_awards_care_coin_when_low_energy(self):
        pet = make_pet(energy=40)
        self.assertEqual(pet.coins, 0)
        sleep(pet, now=NOW)
        self.assertEqual(pet.coins, 2)

    def test_sleep_no_care_coin_when_energy_high(self):
        pet = make_pet(energy=90)
        self.assertEqual(pet.coins, 0)
        sleep(pet, now=NOW)
        self.assertEqual(pet.coins, 0)

    def test_cosy_bed_shortens_sleep(self):
        pet = make_pet(energy=50, inventory={"cosy_bed": 1})
        sleep(pet, now=NOW)
        until = datetime.fromisoformat(pet.sleep["until"])
        started = datetime.fromisoformat(pet.sleep["started"])
        delta_min = (until - started).total_seconds() / 60
        self.assertAlmostEqual(delta_min, 40.0)  # 50 * 0.8


class RefreshSleepTests(unittest.TestCase):
    def test_refresh_sleep_recovers_energy_partial(self):
        pet = make_pet(energy=40)  # duration = 0.02 * 60^2 = 72 minutes
        sleep(pet, now=NOW)
        later = NOW + timedelta(minutes=36)  # halfway
        result = refresh_sleep(pet, later)
        self.assertIsNone(result)  # still asleep
        self.assertEqual(pet.energy, 70)  # halfway from 40 to 100

    def test_refresh_sleep_does_not_double_count_hunger(self):
        pet = make_pet(energy=40, hunger=30)
        sleep(pet, now=NOW)
        later = NOW + timedelta(minutes=50)
        refresh_sleep(pet, later)
        refresh_sleep(pet, later)  # idempotent
        self.assertEqual(pet.hunger, 31)  # half rate: 2/hour * 50min ~ 1.67 -> 1

    def test_refresh_sleep_completes_at_until(self):
        pet = make_pet(energy=40)
        sleep(pet, now=NOW)
        until = datetime.fromisoformat(pet.sleep["until"])
        result = refresh_sleep(pet, until)
        self.assertTrue(result.success)
        self.assertEqual(pet.energy, 100)
        self.assertIsNone(pet.sleep["until"])
        self.assertEqual(pet.sleep["started"], None)

    def test_refresh_sleep_when_not_asleep_is_none(self):
        pet = make_pet(energy=40)
        self.assertIsNone(refresh_sleep(pet, NOW))


class WakeTests(unittest.TestCase):
    def test_wake_early_partial_recovery_and_happiness_penalty(self):
        pet = make_pet(energy=40, happiness=70)
        sleep(pet, now=NOW)
        until = datetime.fromisoformat(pet.sleep["until"])
        started = datetime.fromisoformat(pet.sleep["started"])
        wake_now = started + (until - started) / 4
        result = wake(pet, now=wake_now)
        self.assertTrue(result.success)
        self.assertEqual(pet.happiness, 65)  # -5
        self.assertIsNone(pet.sleep["until"])
        # gained = (100-40) * 0.25 * 0.6 = 9 -> 49
        self.assertEqual(pet.energy, 49)

    def test_wake_when_sleep_finished_is_full_recovery_no_penalty(self):
        pet = make_pet(energy=40, happiness=70)
        sleep(pet, now=NOW)
        until = datetime.fromisoformat(pet.sleep["until"])
        result = wake(pet, now=until + timedelta(minutes=5))
        self.assertTrue(result.success)
        self.assertEqual(pet.energy, 100)
        self.assertEqual(pet.happiness, 70)  # no penalty for natural wake

    def test_wake_when_not_asleep_is_refused(self):
        pet = make_pet(energy=40)
        result = wake(pet)
        self.assertFalse(result.success)
        self.assertEqual(pet.energy, 40)

    def test_actions_refused_while_asleep(self):
        pet = make_pet(energy=40, hunger=50)
        sleep(pet, now=NOW)
        later = NOW + timedelta(minutes=10)
        self.assertFalse(feed(pet, now=later).success)
        self.assertFalse(play(pet, now=later).success)
        self.assertFalse(rest(pet, now=later).success)
        self.assertFalse(sleep(pet, now=later).success)
        self.assertEqual(pet.hunger, 50)
        # wake is allowed
        self.assertTrue(wake(pet, now=later).success)


if __name__ == "__main__":
    unittest.main()
