"""Tests for the economy module."""

import unittest
from petaverse import Pet, content
from petaverse.economy import award_coins, can_afford, buy, use_item, owns
from petaverse.content import item_price


class EconomyTests(unittest.TestCase):
    def test_award_coins_increases_total(self):
        pet = Pet(name="Mochi", coins=5)
        new_total = award_coins(pet, 10)
        self.assertEqual(new_total, 15)
        self.assertEqual(pet.coins, 15)

    def test_award_coins_clamps_negative(self):
        pet = Pet(name="Mochi", coins=5)
        new_total = award_coins(pet, -3)
        self.assertEqual(new_total, 5)
        self.assertEqual(pet.coins, 5)

    def test_can_afford_true(self):
        pet = Pet(name="Mochi", coins=20)
        self.assertTrue(can_afford(pet, "treat"))

    def test_can_afford_false(self):
        pet = Pet(name="Mochi", coins=5)
        self.assertFalse(can_afford(pet, "treat"))

    def test_can_afford_unknown_item(self):
        pet = Pet(name="Mochi", coins=100)
        self.assertFalse(can_afford(pet, "nonexistent"))

    def test_buy_success(self):
        pet = Pet(name="Mochi", coins=20)
        result = buy(pet, "treat")
        self.assertTrue(result.success)
        self.assertEqual(pet.coins, 8)
        self.assertEqual(pet.inventory.get("treat"), 1)

    def test_buy_insufficient_funds(self):
        pet = Pet(name="Mochi", coins=5)
        result = buy(pet, "treat")
        self.assertFalse(result.success)
        self.assertEqual(pet.coins, 5)
        self.assertEqual(pet.inventory.get("treat"), None)

    def test_buy_unknown_item(self):
        pet = Pet(name="Mochi", coins=100)
        result = buy(pet, "nonexistent")
        self.assertFalse(result.success)

    def test_buy_multiple(self):
        pet = Pet(name="Mochi", coins=50)
        buy(pet, "treat")
        buy(pet, "treat")
        self.assertEqual(pet.inventory.get("treat"), 2)

    def test_owns_true(self):
        pet = Pet(name="Mochi", inventory={"treat": 2})
        self.assertTrue(owns(pet, "treat"))

    def test_owns_false(self):
        pet = Pet(name="Mochi", inventory={})
        self.assertFalse(owns(pet, "treat"))

    def test_use_item_treat(self):
        pet = Pet(name="Mochi", hunger=50, happiness=50, bond=10, inventory={"treat": 1})
        result = use_item(pet, "treat")
        self.assertTrue(result.success)
        self.assertEqual(pet.hunger, 35)
        self.assertEqual(pet.happiness, 55)
        self.assertEqual(pet.bond, 11)
        self.assertEqual(pet.inventory.get("treat"), None)

    def test_use_item_treat_bond_bonus_when_liked(self):
        pet = Pet(
            name="Mochi",
            hunger=50,
            happiness=50,
            bond=10,
            inventory={"treat": 1},
            notebook={"counts": {"snack": {"positive": 2, "negative": 0}}},
        )
        result = use_item(pet, "treat")
        self.assertTrue(result.success)
        self.assertEqual(pet.bond, 13)  # +3 bonus

    def test_use_item_tonic(self):
        pet = Pet(name="Mochi", health=40, inventory={"tonic": 1})
        result = use_item(pet, "tonic")
        self.assertTrue(result.success)
        self.assertEqual(pet.health, 60)
        self.assertEqual(pet.inventory.get("tonic"), None)

    def test_use_item_refuses_permanent(self):
        pet = Pet(name="Mochi", inventory={"toy_chase": 1})
        result = use_item(pet, "toy_chase")
        self.assertFalse(result.success)

    def test_use_item_refuses_when_none_owned(self):
        pet = Pet(name="Mochi", inventory={})
        result = use_item(pet, "treat")
        self.assertFalse(result.success)

    def test_item_price(self):
        self.assertEqual(item_price("treat"), 12)
        self.assertEqual(item_price("tonic"), 30)
        self.assertEqual(item_price("toy_chase"), 40)
        self.assertEqual(item_price("cosy_bed"), 120)
        self.assertEqual(item_price("ribbon"), 200)
        self.assertEqual(item_price("hat"), 300)
        self.assertEqual(item_price("nonexistent"), 0)

    def test_care_coin_feed_only_when_hungry(self):
        """feed awards care coin only when hunger >= 40."""
        from petaverse.actions import feed
        pet = Pet(name="Mochi", hunger=40, coins=0)
        feed(pet)
        self.assertEqual(pet.coins, 2)

        pet2 = Pet(name="Mochi", hunger=30, coins=0)
        feed(pet2)
        self.assertEqual(pet2.coins, 0)

    def test_care_coin_rest_only_when_needed(self):
        """rest awards care coin only when health < 100 or sick."""
        from petaverse.actions import rest
        pet = Pet(name="Mochi", health=90, coins=0)
        rest(pet)
        self.assertEqual(pet.coins, 2)

        pet2 = Pet(name="Mochi", health=100, coins=0)
        rest(pet2)
        self.assertEqual(pet2.coins, 0)

        # Sick pet: health < 20 triggers sick=True in clamp()
        pet3 = Pet(name="Mochi", health=10, coins=0)
        rest(pet3)
        self.assertEqual(pet3.coins, 2)

    def test_care_coin_sleep_only_when_low_energy(self):
        """sleep awards care coin only when energy < 60 at start."""
        from petaverse.actions import sleep
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)

        pet = Pet(name="Mochi", energy=50, coins=0)
        sleep(pet, now=now)
        self.assertEqual(pet.coins, 2)

        pet2 = Pet(name="Mochi", energy=60, coins=0)
        sleep(pet2, now=now)
        self.assertEqual(pet2.coins, 0)

    def test_level_up_coins(self):
        """Level up awards coins based on new level * 25."""
        from petaverse.progression import award_xp
        pet = Pet(name="Mochi", xp=99, coins=0)  # level 1
        award_xp(pet, 2)  # xp=101, level 2
        self.assertEqual(pet.level, 2)
        self.assertEqual(pet.coins, 50)  # 25 * 2

    def test_inventory_persistence(self):
        """Inventory items persist through save/load."""
        from petaverse import save_pet, load_pet
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pet.json"
            pet = Pet(name="Mochi", coins=50)
            buy(pet, "treat")
            buy(pet, "tonic")
            save_pet(pet, path)

            loaded = load_pet(path)
            self.assertEqual(loaded.inventory.get("treat"), 1)
            self.assertEqual(loaded.inventory.get("tonic"), 1)


if __name__ == "__main__":
    unittest.main()
