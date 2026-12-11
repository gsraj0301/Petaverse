"""Tests for the presentation theme and layout helpers."""

import unittest

from petaverse import content
from petaverse import theme
from petaverse import cli
from petaverse.cli import Pet


class ThemeTests(unittest.TestCase):
    def test_theme_width_is_clamped(self):
        t = theme.current_theme(color=False)
        self.assertGreaterEqual(t.width, theme.MIN_WIDTH)
        self.assertLessEqual(t.width, theme.MAX_WIDTH)

    def test_paint_is_plain_when_colour_disabled(self):
        out = theme.paint("hi", theme.BOLD, theme.Theme(color=False))
        self.assertEqual(out, "hi")

    def test_paint_wraps_when_colour_enabled(self):
        out = theme.paint("hi", theme.BOLD, theme.Theme(color=True))
        self.assertTrue(out.startswith(theme.BOLD))
        self.assertTrue(out.endswith(theme.RESET))


class PortraitTests(unittest.TestCase):
    def test_every_species_has_portraits(self):
        for key, profile in content.SPECIES.items():
            self.assertIsNotNone(profile.portraits, key)
            self.assertIn("happy", profile.portraits)
            self.assertIn("sleepy", profile.portraits)

    def test_portraits_are_ascii_and_compact(self):
        for profile in content.SPECIES.values():
            for lines in profile.portraits.values():
                for line in lines:
                    self.assertTrue(all(ord(ch) < 128 for ch in line))
                    self.assertLessEqual(len(line), 12)


class StatusLayoutTests(unittest.TestCase):
    def test_status_is_ascii_without_colour(self):
        pet = Pet(name="Mochi", species="cat", coins=5, bond=9)
        text = cli.render_status(pet, cli.Renderer(False))
        self.assertTrue(all(ord(ch) < 128 for ch in text))
        self.assertIn("+", text)
        self.assertIn("|", text)

    def test_status_shows_coins_bond_and_hunger(self):
        pet = Pet(name="Mochi", coins=42, bond=7)
        text = cli.render_status(pet)
        self.assertIn("Coins", text)
        self.assertIn("42", text)
        self.assertIn("Bond", text)
        self.assertIn("7", text)
        self.assertIn("Hunger", text)
