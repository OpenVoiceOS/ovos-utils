# Copyright 2024, OpenVoiceOS
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Unit tests for ovos_utils.dialog module."""

import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import pytest

# ovos_utils.dialog is a deprecated shim (superseded by ovos_spec_tools'
# dialog renderer); this module deliberately keeps exercising it for
# coverage, filtered per-module rather than dropped.
pytestmark = [
    pytest.mark.filterwarnings(
        "ignore:MustacheDialogRenderer is deprecated; use the OVOS-INTENT-2:DeprecationWarning"
    ),
    pytest.mark.filterwarnings(
        "ignore:get_dialog is deprecated; use the OVOS-INTENT-2:DeprecationWarning"
    ),
    pytest.mark.filterwarnings(
        "ignore:load_dialogs is deprecated; use 'ovos_spec_tools.LocaleResources':DeprecationWarning"
    ),
]


class TestMustacheDialogRenderer(unittest.TestCase):
    """Tests for MustacheDialogRenderer class."""

    def test_render_missing_template_returns_name(self) -> None:
        """render should return the template name (with dots replaced) when not found."""
        from ovos_utils.dialog import MustacheDialogRenderer
        r = MustacheDialogRenderer()
        result = r.render("record.not.found")
        self.assertEqual(result, "record not found")

    def test_load_and_render_basic(self) -> None:
        """load_template_file and render should work for a simple dialog file."""
        from ovos_utils.dialog import MustacheDialogRenderer
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            f.write("Hello world\n")
            fname = f.name
        try:
            r = MustacheDialogRenderer()
            r.load_template_file("greeting", fname)
            result = r.render("greeting")
            self.assertEqual(result, "Hello world")
        finally:
            os.unlink(fname)

    def test_load_skips_comments_and_blank_lines(self) -> None:
        """load_template_file should skip lines starting with '#' and blank lines."""
        from ovos_utils.dialog import MustacheDialogRenderer
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            f.write("# comment\n\nHello\n")
            fname = f.name
        try:
            r = MustacheDialogRenderer()
            r.load_template_file("t", fname)
            self.assertEqual(r.templates["t"], ["Hello"])
        finally:
            os.unlink(fname)

    def test_render_with_context(self) -> None:
        """render should substitute context variables using mustache syntax."""
        from ovos_utils.dialog import MustacheDialogRenderer
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            f.write("Hello {{name}}\n")
            fname = f.name
        try:
            r = MustacheDialogRenderer()
            r.load_template_file("greet", fname)
            result = r.render("greet", context={"name": "OVOS"})
            self.assertEqual(result, "Hello OVOS")
        finally:
            os.unlink(fname)

    def test_render_with_index(self) -> None:
        """render with explicit index should pick the correct template line."""
        from ovos_utils.dialog import MustacheDialogRenderer
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            f.write("Line A\nLine B\nLine C\n")
            fname = f.name
        try:
            r = MustacheDialogRenderer()
            r.load_template_file("multi", fname)
            result = r.render("multi", index=1)
            self.assertEqual(result, "Line B")
        finally:
            os.unlink(fname)

    def test_render_populates_recent_phrases(self) -> None:
        """render should track recent phrases to avoid repetition."""
        from ovos_utils.dialog import MustacheDialogRenderer
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            f.write("A\nB\nC\nD\n")
            fname = f.name
        try:
            r = MustacheDialogRenderer()
            r.max_recent_phrases = 2
            r.load_template_file("phrases", fname)

            # Mock random.choice.
            # render calls it twice:
            # 1. line = random.choice(template_functions)
            # 2. line = random.choice(expand_template(line))
            # So for each render call we need 2 values in side_effect.
            with patch("random.choice", side_effect=["A", "A", "B", "B", "C", "C", "A", "A"]):
                out1 = r.render("phrases")
                self.assertEqual(out1, "A")
                self.assertEqual(r.recent_phrases, ["A"])

                out2 = r.render("phrases")
                self.assertEqual(out2, "B")
                self.assertEqual(r.recent_phrases, ["A", "B"])

                out3 = r.render("phrases")
                self.assertEqual(out3, "C")
                # Window size is 2, so "A" should be dropped
                self.assertEqual(r.recent_phrases, ["B", "C"])

                out4 = r.render("phrases")
                self.assertEqual(out4, "A")
                self.assertEqual(r.recent_phrases, ["C", "A"])

            # recent_phrases should not grow beyond max_recent_phrases
            self.assertLessEqual(len(r.recent_phrases), r.max_recent_phrases)
        finally:
            os.unlink(fname)

    def test_render_all_lines_fail(self) -> None:
        """render should raise KeyError when context variables are missing."""
        from ovos_utils.dialog import MustacheDialogRenderer
        r = MustacheDialogRenderer()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            f.write("Hello {name}\n")
            fname = f.name
        try:
            r.load_template_file("fail", fname)
            # missing "name" in context raises KeyError from string.format
            with self.assertRaises(KeyError):
                r.render("fail", context={})
        finally:
            os.unlink(fname)

    def test_render_partial_failure(self) -> None:
        """render should skip lines that fail to expand and pick a valid one."""
        from ovos_utils.dialog import MustacheDialogRenderer
        r = MustacheDialogRenderer()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            # We want two lines: one that works and one that would fail if picked
            # (but render() picks one line first, THEN formats it)
            f.write("VALID LINE\nHello {name}\n")
            fname = f.name
        try:
            r.load_template_file("partial", fname)
            # 1. pick the first line "VALID LINE"
            # 2. pick from its expansion results (just itself)
            with patch("random.choice", side_effect=["VALID LINE", "VALID LINE"]):
                result = r.render("partial")
                self.assertEqual(result, "VALID LINE")

            # A line that needs a missing slot is dropped and the other
            # line is used
            with patch("random.choice",
                       side_effect=["Hello {name}", "VALID LINE",
                                    "VALID LINE"]):
                self.assertEqual(r.render("partial", context={}),
                                 "VALID LINE")
        finally:
            os.unlink(fname)

    def _renderer(self, name, lines):
        from ovos_utils.dialog import MustacheDialogRenderer
        r = MustacheDialogRenderer()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            f.write(lines)
            fname = f.name
        self.addCleanup(os.unlink, fname)
        r.load_template_file(name, fname)
        return r

    def test_render_drops_line_with_missing_slot(self) -> None:
        r = self._renderer("two", "Hello {name}\nPlain line\n")
        for _ in range(50):
            self.assertEqual(r.render("two", context={}), "Plain line")

    def test_render_with_index_skips_failing_line(self) -> None:
        r = self._renderer("idx", "Hello {name}\nPlain line\n")
        for index in (0, 1, 2, 3):
            self.assertEqual(r.render("idx", context={}, index=index),
                             "Plain line")

    def test_render_all_lines_missing_slot_raises_key_error(self) -> None:
        r = self._renderer("bad", "Hello {name}\nBye {other}\n")
        for index in (None, 0, 1):
            with self.assertRaises(KeyError):
                r.render("bad", context={}, index=index)

    def test_render_falls_back_to_recent_line_when_fresh_lines_fail(self) -> None:
        r = self._renderer("recent", "Hello {name}\nPlain line\nOther {x}\n")
        r.recent_phrases = ["Plain line"]
        self.assertEqual(r.render("recent", context={}), "Plain line")

    def test_render_empty_template_list_raises_index_error(self) -> None:
        from ovos_utils.dialog import MustacheDialogRenderer
        r = MustacheDialogRenderer()
        r.templates["empty"] = []
        with self.assertRaises(IndexError):
            r.render("empty")

    def test_render_valid_template_unchanged(self) -> None:
        r = self._renderer("ok", "Hello {name}\nHi {name}\n")
        seen = {r.render("ok", context={"name": "Ann"}) for _ in range(50)}
        self.assertEqual(seen, {"Hello Ann", "Hi Ann"})
        self.assertEqual(r.render("ok", context={"name": "Ann"}, index=1),
                         "Hi Ann")

    def test_render_slot_values_with_template_metacharacters_verbatim(self) -> None:
        """Slot values containing template syntax characters are rendered verbatim."""
        r = self._renderer("album", "the album is {album}\n")
        values = [
            "A|B",
            "<Unknown Album>",
            "<3",
            "3>",
            "<b>Bold</b>",
            "Greatest Hits (Deluxe)",
            "[Remixes]",
            "(a|b)",
            "(unbalanced",
            ")",
            "[unbalanced",
            "]",
            "{other}",
            "{Upper}",
            "{{mustache}}",
            "{",
            "}",
            "a|b (c) [d] <e> {f}",
            r"\1 \g<0> \\",
            "A  B",
            "",
        ]
        for value in values:
            with self.subTest(value=value):
                self.assertEqual(
                    r.render("album", {"album": value}),
                    f"the album is {value}",
                )

    def test_render_template_syntax_with_metacharacter_slot_values(self) -> None:
        """Dialog template syntax still expands while slot values stay verbatim."""
        r = self._renderer(
            "playing",
            "(playing|now playing) {{title}} [by {{artist}}]\n",
        )
        ctx = {"title": "A|B", "artist": "<Unknown> (Deluxe)"}
        expected = {
            "playing A|B",
            "playing A|B by <Unknown> (Deluxe)",
            "now playing A|B",
            "now playing A|B by <Unknown> (Deluxe)",
        }
        seen = {r.render("playing", ctx) for _ in range(80)}
        self.assertEqual(seen, expected)

    def test_render_alternatives_containing_slots_with_metacharacters(self) -> None:
        """Alternative groups wrapping slots expand choices without parsing slot values."""
        r = self._renderer("choice", "({a}|{b})\n")
        seen = {r.render("choice", {"a": "1|2", "b": "[3]"}) for _ in range(40)}
        self.assertEqual(seen, {"1|2", "[3]"})

    def test_render_multiple_repeated_adjacent_and_only_slots(self) -> None:
        """Slot-only, adjacent, repeated, cross-slot, and formatted slots stay verbatim."""
        # Cross-slot brace value must not be re-expanded with another slot
        r = self._renderer("cross", "playing {a} by {b}\n")
        self.assertEqual(
            r.render("cross", {"a": "{b}", "b": "Queen"}),
            "playing {b} by Queen",
        )

        # Slot value containing placeholder-like NUL markers must not collide
        self.assertEqual(
            r.render("cross", {"a": "\x001\x00", "b": "Queen"}),
            "playing \x001\x00 by Queen",
        )

        # Repeated slot name in the same dialog line
        r_rep = self._renderer("rep", "{title} is {title}\n")
        self.assertEqual(r_rep.render("rep", {"title": "A|B"}), "A|B is A|B")

        # Slot-only template
        r_only = self._renderer("only", "{title}\n")
        self.assertEqual(r_only.render("only", {"title": "A|B"}), "A|B")
        self.assertEqual(r_only.render("only", {"title": ""}), "")

        # Adjacent slots
        r_adj = self._renderer("adj", "{first} {last}\n")
        self.assertEqual(
            r_adj.render("adj", {"first": "(A)", "last": "<B>"}),
            "(A) <B>",
        )

        # Uppercase slot names, format specs, nested format specs, and conversions
        r_fmt = self._renderer("fmt", "{Name}: {price:{spec}} - {tag}\n")
        self.assertEqual(
            r_fmt.render(
                "fmt",
                {"Name": "A|B", "price": 3.5, "spec": ".2f", "tag": "[sale]"},
            ),
            "A|B: 3.50 - [sale]",
        )

    def test_render_template_containing_nul_and_escaped_braces(self) -> None:
        """Templates containing NUL characters or escaped braces work with slot values."""
        from ovos_utils.dialog import MustacheDialogRenderer

        r = MustacheDialogRenderer()
        r.templates["nul"] = ["prefix\x00[opt]_0; {title}"]
        seen = {r.render("nul", {"title": "A|B"}) for _ in range(30)}
        self.assertEqual(seen, {"prefix\x00_0; A|B", "prefix\x00opt_0; A|B"})

        r.templates["escaped"] = ["literal {{tag}} and {album}"]
        self.assertEqual(
            r.render("escaped", {"album": "A|B"}),
            "literal {tag} and A|B",
        )

    def test_render_missing_slot_in_optional_or_alternative_drops_line(self) -> None:
        """A line whose optional or alternative slot is missing is deterministically dropped."""
        r = self._renderer(
            "fallback",
            "(playing|now playing) {title} [by {artist}]\nplaying {title}\n",
        )
        for _ in range(50):
            self.assertEqual(
                r.render("fallback", {"title": "A|B"}),
                "playing A|B",
            )

        r_only_opt = self._renderer(
            "only_opt",
            "(playing|now playing) {title} [by {artist}]\n",
        )
        for _ in range(20):
            with self.assertRaises(KeyError):
                r_only_opt.render("only_opt", {"title": "A|B"})

        r_alt = self._renderer("alt", "({a}|{b})\n")
        for _ in range(20):
            with self.assertRaises(KeyError):
                r_alt.render("alt", {"a": "X"})

    def test_render_malformed_dialog_template_still_raises(self) -> None:
        """Genuine syntax errors in the dialog template itself still raise MalformedTemplate."""
        from ovos_spec_tools import MalformedTemplate

        for bad_line in ("the album is (unbalanced {album}\n",
                         "the album is A|B {album}\n"):
            with self.subTest(bad_line=bad_line):
                r = self._renderer("bad_tpl", bad_line)
                with self.assertRaises(MalformedTemplate):
                    r.render("bad_tpl", {"album": "OK"})


class TestLoadDialogs(unittest.TestCase):
    """Tests for load_dialogs function."""

    def test_load_from_directory(self) -> None:
        """load_dialogs should load all .dialog files from a directory."""
        from ovos_utils.dialog import load_dialogs, MustacheDialogRenderer
        with tempfile.TemporaryDirectory() as tmpdir:
            dialog_file = os.path.join(tmpdir, "greeting.dialog")
            with open(dialog_file, "w") as f:
                f.write("Hi there\n")
            renderer = load_dialogs(tmpdir)
        self.assertIsInstance(renderer, MustacheDialogRenderer)
        self.assertIn("greeting", renderer.templates)

    def test_load_missing_directory_returns_renderer(self) -> None:
        """load_dialogs should return an empty renderer for a non-existent dir."""
        from ovos_utils.dialog import load_dialogs, MustacheDialogRenderer
        renderer = load_dialogs("/nonexistent/path/dialog")
        self.assertIsInstance(renderer, MustacheDialogRenderer)
        self.assertEqual(renderer.templates, {})

    def test_load_with_existing_renderer(self) -> None:
        """load_dialogs should populate an existing renderer when passed."""
        from ovos_utils.dialog import load_dialogs, MustacheDialogRenderer
        with tempfile.TemporaryDirectory() as tmpdir:
            dialog_file = os.path.join(tmpdir, "bye.dialog")
            with open(dialog_file, "w") as f:
                f.write("Goodbye\n")
            existing = MustacheDialogRenderer()
            result = load_dialogs(tmpdir, renderer=existing)
        self.assertIs(result, existing)
        self.assertIn("bye", result.templates)

    def test_load_ignores_non_dialog_files(self) -> None:
        """load_dialogs should ignore files that do not end with .dialog."""
        from ovos_utils.dialog import load_dialogs
        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, "readme.txt"), "w") as f:
                f.write("not a dialog\n")
            renderer = load_dialogs(tmpdir)
        self.assertEqual(renderer.templates, {})


class TestGetDialog(unittest.TestCase):
    """Tests for get_dialog function."""

    def test_get_dialog_returns_phrase_when_no_file(self) -> None:
        """get_dialog should return the phrase itself when no resource file found."""
        from ovos_utils.dialog import get_dialog
        with patch("ovos_utils.dialog.resolve_resource_file", return_value=None):
            result = get_dialog("hello.world", lang="en-us")
        self.assertEqual(result, "hello.world")

    def test_get_dialog_returns_rendered_content(self) -> None:
        """get_dialog should load and render template when resource file found."""
        from ovos_utils.dialog import get_dialog
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            f.write("Hello from dialog\n")
            fname = f.name
        try:
            with patch("ovos_utils.dialog.resolve_resource_file",
                       return_value=fname):
                result = get_dialog("greeting", lang="en-us")
            self.assertEqual(result, "Hello from dialog")
        finally:
            os.unlink(fname)

    def test_get_dialog_preserves_slot_metacharacters(self) -> None:
        """get_dialog should not parse metacharacters in context slot values."""
        from ovos_utils.dialog import get_dialog
        with tempfile.NamedTemporaryFile(mode="w", suffix=".dialog",
                                         delete=False) as f:
            f.write("the album is {{album}}\n")
            fname = f.name
        try:
            with patch("ovos_utils.dialog.resolve_resource_file",
                       return_value=fname):
                result = get_dialog("album", lang="en-us",
                                    context={"album": "A|B <3"})
            self.assertEqual(result, "the album is A|B <3")
        finally:
            os.unlink(fname)

    def test_get_dialog_none_lang_uses_config(self) -> None:
        """get_dialog with lang=None should try to read config for language."""
        from ovos_utils.dialog import get_dialog
        with patch("ovos_utils.dialog.resolve_resource_file", return_value=None) as mock_resolve:
            with patch("ovos_utils.dialog.log_deprecation"):
                # Should not raise even when ovos_config is absent
                result = get_dialog("my.phrase", lang=None)
        self.assertEqual(result, "my.phrase")
        # Check that it tried to resolve with some lang (fallback or config)
        self.assertTrue(mock_resolve.called)
        call_args = mock_resolve.call_args[0][0]
        # By default get_dialog falls back to "en-us" if config fails
        self.assertIn("text/en-us/", call_args)

    def test_get_dialog_none_lang_config_import_error(self) -> None:
        """get_dialog with lang=None should fall back to en-us on ImportError."""
        from ovos_utils.dialog import get_dialog
        with patch("ovos_utils.dialog.resolve_resource_file", return_value=None) as mock_resolve:
            with patch("ovos_utils.dialog.log_deprecation"):
                with patch.dict("sys.modules", {"ovos_config": None}):
                    # ImportError path — falls back gracefully
                    result = get_dialog("test", lang=None)
        self.assertEqual(result, "test")
        mock_resolve.assert_called_once()
        self.assertIn("text/en-us/test.dialog", mock_resolve.call_args[0][0])


class TestJoinList(unittest.TestCase):
    """Tests for join_list function."""

    def test_empty_list(self) -> None:
        """join_list with empty list should return empty string."""
        from ovos_utils.dialog import join_list
        result = join_list([], "and")
        self.assertEqual(result, "")

    def test_single_item(self) -> None:
        """join_list with one item should return that item as string."""
        from ovos_utils.dialog import join_list
        result = join_list(["apple"], "and")
        self.assertEqual(result, "apple")

    @patch("ovos_utils.dialog.translate_word", return_value="and")
    def test_multiple_items(self, mock_translate: MagicMock) -> None:
        """join_list with multiple items should join with comma and connector."""
        from ovos_utils.dialog import join_list
        result = join_list(["a", "b", "c"], "and", lang="en-us")
        self.assertEqual(result, "a, b and c")
        mock_translate.assert_called_once_with("and", "en-us")

    @patch("ovos_utils.dialog.translate_word", return_value="or")
    def test_custom_separator(self, mock_translate: MagicMock) -> None:
        """join_list with custom sep should use it between items."""
        from ovos_utils.dialog import join_list
        result = join_list(["a", "b", "c"], "or", sep=";", lang="en-us")
        self.assertEqual(result, "a; b or c")


if __name__ == "__main__":
    unittest.main()
