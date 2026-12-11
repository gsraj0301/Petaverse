"""Tests for the terminal presentation helpers and adoption flow."""

import io
import os
import random
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from unittest import mock

from petaverse import Pet
from petaverse import cli


class RenderBarTests(unittest.TestCase):
    def test_empty_bar(self):
        self.assertEqual(cli.render_bar(0, width=10), "[----------]")

    def test_full_bar(self):
        self.assertEqual(cli.render_bar(100, width=10), "[##########]")

    def test_half_bar(self):
        bar = cli.render_bar(50, width=20)
        self.assertEqual(bar.count("#"), 10)
        self.assertEqual(bar.count("-"), 10)

    def test_out_of_range_is_clamped(self):
        self.assertEqual(cli.render_bar(-50, width=10), "[----------]")
        self.assertEqual(cli.render_bar(500, width=10), "[##########]")

    def test_renderer_colours_the_bar_when_enabled(self):
        coloured = cli.render_bar(10, width=10, renderer=cli.Renderer(True))
        self.assertIn(cli.RED, coloured)
        self.assertTrue(coloured.endswith(cli.RESET))

    def test_renderer_leaves_the_bar_plain_when_disabled(self):
        plain = cli.render_bar(10, width=10, renderer=cli.Renderer(False))
        self.assertEqual(plain, "[#---------]")
        self.assertNotIn("\033[", plain)


class RenderTests(unittest.TestCase):
    def test_render_pet_uses_species_face_for_mood(self):
        pet = Pet(name="Mochi", species="cat")
        self.assertEqual(cli.render_pet(pet), "(=^.^=)")

    def test_render_pet_changes_with_mood(self):
        pet = Pet(name="Mochi", species="cat", energy=10)
        self.assertIn("zZ", cli.render_pet(pet))

    def test_render_status_contains_key_fields(self):
        pet = Pet(name="Mochi", species="dog", primary="loyal")
        text = cli.render_status(pet)
        self.assertIn("Mochi", text)
        self.assertIn("Dog", text)
        self.assertIn("Loyal", text)
        self.assertIn("Hunger", text)
        self.assertIn("Personality", text)

    def test_render_status_shows_secondary_trait(self):
        pet = Pet(name="Mochi", primary="lazy", secondary="curious")
        text = cli.render_status(pet)
        self.assertIn("Lazy + Curious", text)

    def test_style_disabled_returns_plain_text(self):
        self.assertEqual(cli.style("hello", cli.BOLD, enabled=False), "hello")

    def test_style_enabled_wraps_text(self):
        styled = cli.style("hello", cli.BOLD, enabled=True)
        self.assertTrue(styled.startswith(cli.BOLD))
        self.assertTrue(styled.endswith(cli.RESET))

    def test_status_uses_colour_when_enabled(self):
        pet = Pet(name="Mochi", species="dog", primary="loyal")
        self.assertIn("\033[", cli.render_status(pet, cli.Renderer(True)))

    def test_status_is_plain_when_colour_disabled(self):
        pet = Pet(name="Mochi", species="dog", primary="loyal")
        text = cli.render_status(pet, cli.Renderer(False))
        self.assertNotIn("\033[", text)
        self.assertIn("Hunger", text)

    def test_menu_and_help_are_plain_when_colour_disabled(self):
        menu = cli.render_menu(cli.Renderer(False))
        help_text = cli.render_help(cli.Renderer(False))
        self.assertNotIn("\033[", menu)
        self.assertNotIn("\033[", help_text)
        self.assertIn("feed", menu.lower())
        self.assertIn("rename", help_text.lower())

    def test_supports_color_respects_no_color(self):
        stream = mock.Mock()
        stream.isatty.return_value = True
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
            self.assertFalse(cli._supports_color(stream))


class MenuTests(unittest.TestCase):
    def test_known_choices(self):
        self.assertEqual(cli.parse_menu_choice("1"), "feed")
        self.assertEqual(cli.parse_menu_choice("6"), "exit")

    def test_whitespace_is_ignored(self):
        self.assertEqual(cli.parse_menu_choice("  2  "), "play")

    def test_aliases_are_case_insensitive(self):
        self.assertEqual(cli.parse_menu_choice("F"), "feed")
        self.assertEqual(cli.parse_menu_choice("  Q  "), "exit")
        self.assertEqual(cli.parse_menu_choice("?"), "help")
        self.assertEqual(cli.parse_menu_choice("rename"), "rename")

    def test_unknown_choice_returns_none(self):
        self.assertIsNone(cli.parse_menu_choice("99"))
        self.assertIsNone(cli.parse_menu_choice("hello"))


class AdoptionTests(unittest.TestCase):
    def test_adoption_builds_requested_pet(self):
        answers = ["1", "1", "n", "Mochi"]
        with mock.patch("builtins.input", side_effect=answers):
            with redirect_stdout(io.StringIO()):
                pet = cli.adopt()
        self.assertEqual(pet.name, "Mochi")
        self.assertEqual(pet.species, "cat")
        self.assertEqual(pet.primary, "playful")
        self.assertIsNone(pet.secondary)

    def test_adoption_with_secondary_trait(self):
        answers = ["2", "1", "y", "1", "Rex"]
        with mock.patch("builtins.input", side_effect=answers):
            with redirect_stdout(io.StringIO()):
                pet = cli.adopt()
        self.assertEqual(pet.species, "dog")
        self.assertEqual(pet.primary, "playful")
        self.assertEqual(pet.secondary, "lazy")

    def test_invalid_input_is_retried(self):
        answers = ["9", "1", "0", "1", "n", "Mochi"]
        with mock.patch("builtins.input", side_effect=answers):
            with redirect_stdout(io.StringIO()):
                pet = cli.adopt()
        self.assertEqual(pet.name, "Mochi")
        self.assertEqual(pet.species, "cat")


class FeedbackTests(unittest.TestCase):
    def test_action_feedback_shows_stat_deltas(self):
        pet = Pet(name="Mochi")
        outputs = []
        inputs = iter(["1", "6"])
        with mock.patch.object(cli, "save_pet"):
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=lambda prompt: next(inputs),
                output=outputs.append,
            )
        self.assertTrue(
            any("Hunger -25" in out and "Happiness +5" in out for out in outputs)
        )

    def test_scene_flavor_is_cosmetic_and_bounded(self):
        pet = Pet(name="Mochi", species="parrot", primary="curious")
        before = pet.to_dict()
        lines = cli._scene_flavor(pet, random.Random(3))
        self.assertGreaterEqual(len(lines), 1)
        self.assertLessEqual(len(lines), 2)
        self.assertEqual(len(lines), len(set(lines)))
        self.assertEqual(pet.to_dict(), before)


class WatchTests(unittest.TestCase):
    def _watch_gameplay_keys(self, flavor_seed):
        pet = Pet(name="Mochi", species="cat", primary="curious")
        keys = []
        original_pick = cli.events.pick_event

        def record(pet_arg, rng):
            event = original_pick(pet_arg, rng)
            keys.append(event.key)
            return event

        inputs = iter(["5", "6"])
        with (
            mock.patch.object(cli.events, "pick_event", side_effect=record),
            mock.patch.object(cli.events, "apply_event", return_value="event"),
            mock.patch.object(cli, "save_pet"),
        ):
            cli.run_loop(
                pet,
                random.Random(42),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=lambda prompt: next(inputs),
                output=lambda *args, **kwargs: None,
                flavor_rng=random.Random(flavor_seed),
            )
        return keys

    def test_watch_applies_exactly_one_gameplay_event(self):
        pet = Pet(name="Mochi")
        outputs = []
        inputs = iter(["5", "6"])
        with (
            mock.patch.object(cli.events, "apply_event", return_value="event") as apply,
            mock.patch.object(cli, "save_pet"),
        ):
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=lambda prompt: next(inputs),
                output=outputs.append,
                flavor_rng=random.Random(0),
            )
        apply.assert_called_once()
        self.assertTrue(any("Scene:" in out for out in outputs))
        self.assertTrue(any("~ " in out for out in outputs))

    def test_watch_flavor_does_not_consume_gameplay_rng(self):
        self.assertEqual(
            self._watch_gameplay_keys(flavor_seed=1),
            self._watch_gameplay_keys(flavor_seed=999),
        )


class RunLoopTests(unittest.TestCase):
    def _run(self, inputs):
        pet = Pet(name="Mochi")
        outputs = []
        iterator = iter(inputs)
        with mock.patch.object(cli, "save_pet") as save:
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=lambda prompt: next(iterator),
                output=outputs.append,
            )
        return save, outputs

    def test_exit_saves_the_pet(self):
        save, _ = self._run(["6"])
        save.assert_called()

    def test_invalid_input_is_retried_not_fatal(self):
        save, outputs = self._run(["nonsense", "6"])
        self.assertTrue(any("did not understand" in out for out in outputs))
        save.assert_called()

    def test_help_does_not_save_until_exit(self):
        save, outputs = self._run(["h", "6"])
        self.assertTrue(any("Petaverse help" in out for out in outputs))
        save.assert_called_once()

    def test_rename_updates_name_and_saves(self):
        pet = Pet(name="Mochi")
        save = mock.Mock()
        outputs = []
        inputs = iter(["r", "  Nova  ", "6"])
        with mock.patch.object(cli, "save_pet", save):
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=lambda prompt: next(inputs),
                output=outputs.append,
            )
        self.assertEqual(pet.name, "Nova")
        save.assert_called()

    def test_rename_accepts_unicode(self):
        pet = Pet(name="Mochi")
        inputs = iter(["r", "こゆき", "6"])
        with mock.patch.object(cli, "save_pet"):
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=lambda prompt: next(inputs),
                output=lambda *args, **kwargs: None,
            )
        self.assertEqual(pet.name, "こゆき")

    def test_rename_rejects_blank_and_retries(self):
        pet = Pet(name="Mochi")
        outputs = []
        inputs = iter(["r", "   ", "Kumo", "6"])
        with mock.patch.object(cli, "save_pet"):
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=lambda prompt: next(inputs),
                output=outputs.append,
            )
        self.assertEqual(pet.name, "Kumo")
        self.assertTrue(any("must not be empty" in out for out in outputs))

    def test_rename_rejects_overlong_name(self):
        pet = Pet(name="Mochi")
        inputs = iter(["r", "x" * 25, "Kumo", "6"])
        with mock.patch.object(cli, "save_pet"):
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=lambda prompt: next(inputs),
                output=lambda *args, **kwargs: None,
            )
        self.assertEqual(pet.name, "Kumo")

    def test_ctrl_c_saves_and_returns(self):
        pet = Pet(name="Mochi")
        with mock.patch.object(cli, "save_pet") as save:
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=mock.Mock(side_effect=KeyboardInterrupt),
                output=lambda *args, **kwargs: None,
            )
        save.assert_called_once()

    def test_ctrl_d_saves_and_returns(self):
        pet = Pet(name="Mochi")
        with mock.patch.object(cli, "save_pet") as save:
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=mock.Mock(side_effect=EOFError),
                output=lambda *args, **kwargs: None,
            )
        save.assert_called_once()


class Phase2ScreenTests(unittest.TestCase):
    def _run(self, pet, inputs):
        outputs = []
        iterator = iter(inputs)
        with mock.patch.object(cli, "save_pet"):
            cli.run_loop(
                pet,
                random.Random(0),
                save_path="ignored.json",
                renderer=cli.Renderer(False),
                input_func=lambda prompt: next(iterator),
                output=outputs.append,
            )
        return outputs

    def test_status_shows_coins_bond_and_sleep(self):
        pet = Pet(name="Mochi", coins=42, bond=7)
        text = cli.render_status(pet)
        self.assertIn("Coins", text)
        self.assertIn("42", text)
        self.assertIn("Bond", text)

    def test_menu_lists_phase2_screens(self):
        menu = cli.render_menu(cli.Renderer(False))
        for label in ("Game", "Shop", "Bag", "Notebook", "Wake"):
            self.assertIn(label, menu)

    def test_notebook_lists_confirmed_likes(self):
        pet = Pet(name="Mochi")
        pet.notebook = {"counts": {"chase": {"positive": 2, "negative": 0}}}
        text = cli.render_notebook(pet)
        self.assertIn("Likes", text)
        self.assertIn("Chase", text)

    def test_shop_render_lists_every_item(self):
        text = cli.render_shop(Pet(name="Mochi", coins=100))
        self.assertIn("Treat", text)
        self.assertIn("Cosy Bed", text)
        self.assertIn("100", text)

    def test_empty_bag_message(self):
        self.assertIn("empty", cli.render_inventory(Pet(name="Mochi")))

    def test_minigame_flow_from_menu(self):
        pet = Pet(name="Mochi", energy=100)
        pet.story = {"beat": 5, "flags": {}}
        outputs = self._run(pet, ["g", "1", "6"])
        self.assertTrue(any("played" in out for out in outputs))
        self.assertLess(pet.energy, 100)

    def test_shop_purchase_from_menu(self):
        pet = Pet(name="Mochi", coins=100)
        pet.story = {"beat": 5, "flags": {}}
        self._run(pet, ["b", "1", "0", "6"])
        self.assertEqual(pet.inventory.get("treat"), 1)
        self.assertEqual(pet.coins, 88)

    def test_inventory_use_from_menu(self):
        pet = Pet(name="Mochi", hunger=80, inventory={"treat": 1})
        pet.story = {"beat": 5, "flags": {}}
        self._run(pet, ["v", "1", "6"])
        self.assertEqual(pet.hunger, 65)
        self.assertNotIn("treat", pet.inventory)

    def test_wake_ends_sleep_from_menu(self):
        now = datetime.now(timezone.utc)
        pet = Pet(
            name="Mochi",
            sleep={
                "until": (now + timedelta(minutes=60)).isoformat(),
                "started": now.isoformat(),
                "start_energy": 40,
                "start_hunger": 30,
            },
        )
        pet.story = {"beat": 5, "flags": {}}
        outputs = self._run(pet, ["k", "6"])
        self.assertIsNone(pet.sleep.get("until"))
        self.assertTrue(any("grumpy" in out for out in outputs))


if __name__ == "__main__":
    unittest.main()
