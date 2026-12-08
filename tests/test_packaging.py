"""Checks that the packaging metadata and README stay release-ready."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PackagingTests(unittest.TestCase):
    def test_readme_exists_and_has_install_and_library_examples(self):
        readme = ROOT / "README.md"
        self.assertTrue(readme.exists())
        text = readme.read_text(encoding="utf-8")
        self.assertIn("pip install petaverse", text)
        self.assertIn("from petaverse import", text)
        self.assertIn("simulate(", text)

    def test_pyproject_declares_readme_and_zero_dependencies(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('readme = "README.md"', text)
        self.assertIn("dependencies = []", text)
        self.assertIn('dynamic = ["version"]', text)

    def test_readme_contains_no_franchise_material(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8").lower()
        for term in ("pikachu", "chopper", "pokemon", "pokémon", "one piece"):
            with self.subTest(term=term):
                self.assertNotIn(term, text)


if __name__ == "__main__":
    unittest.main()
