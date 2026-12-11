"""Guard tests for the downward-only dependency rule."""

import ast
import unittest
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "src" / "petaverse"

SIBLINGS = {
    "content",
    "pet",
    "actions",
    "progression",
    "simulation",
    "events",
    "economy",
    "minigame",
    "story",
    "storage",
    "cli",
}

ALLOWED = {
    "content": set(),
    "pet": {"content"},
    "actions": {"pet", "content", "progression", "economy", "minigame"},
    "progression": {"content"},
    "simulation": {"pet", "content"},
    "events": {"pet", "content", "progression"},
    "economy": {"content"},
    "minigame": {"content", "pet", "economy", "progression"},
    "story": {"content", "pet", "economy"},
    "storage": {"pet", "content"},
    "cli": SIBLINGS,
}


def sibling_imports(module: str) -> set[str]:
    tree = ast.parse((PACKAGE_DIR / f"{module}.py").read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imported.add(node.module.split(".")[0])
            elif node.level:
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
    return imported & SIBLINGS


class DependencyTests(unittest.TestCase):
    def test_dependencies_point_downward(self):
        for module, allowed in ALLOWED.items():
            with self.subTest(module=module):
                self.assertLessEqual(sibling_imports(module), allowed)

    def test_content_has_no_package_imports(self):
        self.assertEqual(sibling_imports("content"), set())

    def test_game_logic_never_imports_cli_or_storage(self):
        for module in ("pet", "actions", "progression", "simulation", "events", "economy", "minigame", "story"):
            with self.subTest(module=module):
                imports = sibling_imports(module)
                self.assertNotIn("cli", imports)
                self.assertNotIn("storage", imports)


if __name__ == "__main__":
    unittest.main()
