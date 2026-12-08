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
        self.assertEqual(data["version"], 1)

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
