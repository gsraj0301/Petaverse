"""Tests for the documented public library surface and entry points."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import petaverse

ROOT = Path(__file__).resolve().parents[1]

DOCUMENTED_NAMES = [
    "Pet",
    "Mood",
    "Species",
    "Personality",
    "ActionResult",
    "feed",
    "play",
    "rest",
    "sleep",
    "simulate",
    "SimulationResult",
    "load_pet",
    "save_pet",
    "get_save_path",
    "award_xp",
    "level_for_xp",
    "stage_for",
    "wake",
    "is_asleep",
    "sleep_remaining_minutes",
    "EconomyResult",
    "award_coins",
    "can_afford",
    "owns",
    "buy",
    "use_item",
    "RoundResult",
    "can_play",
    "offer",
    "resolve",
    "rank_activities",
    "hint_for",
    "due_beat",
    "advance",
    "mark_read",
]


class PublicApiTests(unittest.TestCase):
    def test_version_is_a_string(self):
        self.assertIsInstance(petaverse.__version__, str)
        self.assertRegex(petaverse.__version__, r"^\d+\.\d+\.\d+")

    def test_all_exported_names_exist(self):
        for name in petaverse.__all__:
            self.assertTrue(hasattr(petaverse, name), name)

    def test_documented_names_are_exported(self):
        for name in DOCUMENTED_NAMES:
            self.assertTrue(hasattr(petaverse, name), name)

    def test_library_drives_a_pet_without_the_cli(self):
        pet = petaverse.Pet(name="Mochi", species="dog", primary="loyal")
        self.assertTrue(petaverse.feed(pet).success)
        self.assertTrue(petaverse.play(pet).success)
        self.assertTrue(petaverse.sleep(pet).success)
        self.assertIn(pet.mood, set(petaverse.Mood))

    def test_public_api_round_trips_through_disk(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pet.json"
            pet = petaverse.Pet(name="Mochi", species="kitsune")
            petaverse.save_pet(pet, path)
            loaded = petaverse.load_pet(path)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.to_dict(), pet.to_dict())


class EntryPointTests(unittest.TestCase):
    def _run(self, args):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        return subprocess.run(
            [sys.executable, *args],
            capture_output=True,
            text=True,
            env=env,
        )

    def test_module_entry_point_shows_help(self):
        result = self._run(["-m", "petaverse", "--help"])
        self.assertEqual(result.returncode, 0)
        self.assertIn("petaverse", result.stdout)
        self.assertIn("--save-path", result.stdout)

    def test_console_script_is_declared(self):
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("[project.scripts]", pyproject)
        self.assertIn('petaverse = "petaverse.cli:main"', pyproject)


if __name__ == "__main__":
    unittest.main()
