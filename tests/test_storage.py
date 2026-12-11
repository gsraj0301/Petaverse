"""Tests for saving, loading, paths, and corrupt-file recovery."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from petaverse import Pet, get_save_path, load_pet, save_pet


class StorageTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.path = self.dir / "pet.json"

    def test_missing_file_returns_none(self):
        self.assertIsNone(load_pet(self.path))

    def test_save_then_load_round_trip(self):
        pet = Pet(
            name="Mochi",
            species="parrot",
            primary="shy",
            secondary="curious",
            hunger=44,
        )
        returned = save_pet(pet, self.path)
        self.assertEqual(returned, self.path)

        loaded = load_pet(self.path)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.to_dict(), pet.to_dict())

    def test_save_creates_parent_directories(self):
        nested = self.dir / "a" / "b" / "pet.json"
        save_pet(Pet(name="Mochi"), nested)
        self.assertTrue(nested.exists())

    def test_save_leaves_no_temp_files(self):
        save_pet(Pet(name="Mochi"), self.path)
        self.assertEqual(list(self.dir.glob("*.tmp")), [])

    def test_saved_file_is_valid_utf8_json(self):
        import json

        save_pet(Pet(name="Mochi", species="kitsune"), self.path)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "Mochi")
        self.assertEqual(data["species"], "kitsune")
        self.assertEqual(data["version"], 3)

    def test_v1_save_migrates_to_v3_defaults(self):
        import json

        v1 = {
            "version": 1,
            "name": "Mochi",
            "species": "cat",
            "primary": "curious",
            "secondary": None,
            "hunger": 30,
            "happiness": 70,
            "energy": 70,
            "health": 10,
            "interactions": 0,
            "created_at": "2026-01-01T00:00:00+00:00",
            "last_updated": "2026-01-01T00:00:00+00:00",
        }
        self.path.write_text(json.dumps(v1), encoding="utf-8")
        pet = load_pet(self.path)
        self.assertIsNotNone(pet)
        self.assertEqual(pet.xp, 0)
        self.assertTrue(pet.sick)  # v1 derived sick from health < 20
        self.assertEqual(pet.coins, 0)
        self.assertEqual(pet.bond, 0)
        self.assertEqual(len(pet.quirks), 2)
        self.assertEqual(pet.notebook, {"counts": {}})
        self.assertEqual(pet.inventory, {})
        self.assertEqual(pet.keepsakes, [])
        self.assertEqual(pet.story, {"beat": 0, "flags": {}})
        self.assertEqual(
            pet.daily, {"date": None, "rounds": 0, "care_bond": 0, "care_xp": 0}
        )
        self.assertEqual(
            pet.sleep,
            {"until": None, "started": None, "start_energy": None, "start_hunger": None},
        )

    def test_v2_save_migrates_to_v3_and_assigns_stable_quirks(self):
        import json

        v2 = {
            "version": 2,
            "name": "Mochi",
            "species": "dog",
            "primary": "playful",
            "secondary": "curious",
            "hunger": 30,
            "happiness": 70,
            "energy": 70,
            "health": 100,
            "interactions": 3,
            "xp": 150,
            "sick": False,
            "journal": [{"at": "2026-01-01T00:00:00+00:00", "kind": "note", "text": "hi"}],
            "created_at": "2026-01-01T00:00:00+00:00",
            "last_updated": "2026-01-02T00:00:00+00:00",
        }
        self.path.write_text(json.dumps(v2), encoding="utf-8")
        pet1 = load_pet(self.path)
        self.path.write_text(json.dumps(v2), encoding="utf-8")
        pet2 = load_pet(self.path)
        self.assertIsNotNone(pet1)
        self.assertEqual(pet1.xp, 150)
        self.assertFalse(pet1.sick)
        self.assertEqual(pet1.coins, 0)
        self.assertEqual(pet1.bond, 0)
        self.assertEqual(len(pet1.quirks), 2)
        self.assertEqual(pet1.quirks, pet2.quirks)  # deterministic lazy assignment
        self.assertEqual(pet1.sleep["until"], None)

    def test_v3_round_trip_preserves_new_fields(self):
        pet = Pet(
            name="Mochi",
            species="parrot",
            primary="shy",
            coins=42,
            bond=17,
            quirks=["loves_nap", "dislikes_chase"],
            notebook={"counts": {"nap": {"positive": 2, "negative": 0}}},
            inventory={"treat": 2},
            keepsakes=["keepsake_1"],
            story={"beat": 1, "flags": {"beat_1_read": True}},
            daily={"date": "2026-12-10", "rounds": 3, "care_bond": 2},
            sleep={"until": None, "started": None, "start_energy": None},
        )
        save_pet(pet, self.path)
        loaded = load_pet(self.path)
        self.assertEqual(loaded.coins, 42)
        self.assertEqual(loaded.bond, 17)
        self.assertEqual(loaded.quirks, ["loves_nap", "dislikes_chase"])
        self.assertEqual(loaded.notebook["counts"]["nap"]["positive"], 2)
        self.assertEqual(loaded.inventory, {"treat": 2})
        self.assertEqual(loaded.keepsakes, ["keepsake_1"])
        self.assertEqual(loaded.story["beat"], 1)
        self.assertEqual(loaded.daily["rounds"], 3)

    def test_corrupt_json_is_backed_up_not_deleted(self):
        self.path.write_text("{not valid json", encoding="utf-8")
        self.assertIsNone(load_pet(self.path))
        self.assertFalse(self.path.exists())

        backups = list(self.dir.glob("pet.json.corrupt-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), "{not valid json")

    def test_non_object_json_is_backed_up(self):
        self.path.write_text("[1, 2, 3]", encoding="utf-8")
        self.assertIsNone(load_pet(self.path))
        self.assertEqual(len(list(self.dir.glob("pet.json.corrupt-*"))), 1)

    def test_partial_data_is_repaired_not_treated_as_corrupt(self):
        self.path.write_text('{"name": "Mochi", "hunger": 999}', encoding="utf-8")
        pet = load_pet(self.path)
        self.assertIsNotNone(pet)
        self.assertEqual(pet.name, "Mochi")
        self.assertEqual(pet.hunger, 100)
        self.assertEqual(list(self.dir.glob("pet.json.corrupt-*")), [])

    def test_env_override_sets_save_path(self):
        with mock.patch.dict(
            os.environ, {"PETAVERSE_SAVE_PATH": str(self.path)}, clear=False
        ):
            self.assertEqual(get_save_path(), self.path)

    def test_default_path_uses_petaverse_directory(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PETAVERSE_SAVE_PATH", None)
            os.environ.pop("XDG_DATA_HOME", None)
            path = get_save_path()
        self.assertEqual(path.name, "pet.json")
        self.assertEqual(path.parent.name, "petaverse")


    def test_unicode_name_round_trips(self):
        pet = Pet(name="Mochi 猫", species="kitsune")
        save_pet(pet, self.path)
        raw = self.path.read_text(encoding="utf-8")
        self.assertIn("Mochi 猫", raw)
        loaded = load_pet(self.path)
        self.assertEqual(loaded.name, "Mochi 猫")


if __name__ == "__main__":
    unittest.main()
