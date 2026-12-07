import json
import sys
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plug-ins" / "serif-dialogue"
sys.path.insert(0, str(PLUGIN))

from serif_core import (
    LayoutError,
    panel_size,
    place_panels,
    rounded_radius,
    validate_text,
    wrap_text,
)


class LayoutTests(unittest.TestCase):
    def test_auto_overlap_inset_and_bottom_margin(self):
        layout = place_panels(
            (1280, 720),
            (700, 180),
            (240, 64),
            margin=32,
            inset=24,
            body_padding=24,
            name_padding=12,
            body_outline=4,
            name_outline=4,
            top_extra=32,
        )
        self.assertEqual((layout.body.x, layout.body.y), (290, 508))
        self.assertEqual((layout.name.x, layout.name.y), (314, 476))
        self.assertEqual(layout.body_text, (318, 568))

    def test_manual_position(self):
        layout = place_panels(
            (640, 480),
            (400, 160),
            (200, 50),
            margin=20,
            inset=30,
            body_x=10,
            body_y=200,
            name_x=45,
            name_y=180,
            body_padding=10,
            name_padding=10,
            body_outline=2,
            name_outline=2,
            top_extra=25,
        )
        self.assertEqual((layout.name.x, layout.name.y), (45, 180))
        self.assertEqual(layout.body_text, (22, 237))

    def test_reject_outside_including_name_above_canvas(self):
        with self.assertRaises(LayoutError):
            place_panels(
                (100, 100),
                (90, 90),
                (50, 40),
                margin=0,
                inset=5,
                body_padding=1,
                name_padding=1,
                body_outline=0,
                name_outline=0,
                top_extra=20,
            )

    def test_panel_does_not_clip_text_and_outlines(self):
        self.assertEqual(panel_size((100, 50), 12, 4, top_extra=30), (132, 112))
        with self.assertRaises(LayoutError):
            panel_size((100, 50), 12, 4, width=120)
        with self.assertRaises(LayoutError):
            panel_size((100, 50), 12, 4, height=80, top_extra=30)

    def test_radius_scales_with_shorter_side(self):
        self.assertEqual(rounded_radius(400, 100, 30), 15)
        self.assertEqual(rounded_radius(100, 400, 100), 50)
        self.assertEqual(rounded_radius(100, 50, 0), 0)

    def test_input_validation(self):
        self.assertEqual(validate_text("a\r\nb\rc"), "a\nb\nc")
        for text in (" ", "\x00text", "a" * 10001):
            with self.subTest(text=text[:20]), self.assertRaises(LayoutError):
                validate_text(text)


class WrapTests(unittest.TestCase):
    def test_japanese_and_explicit_empty_paragraphs(self):
        text = "これはテストです。\n\n次の行です。"
        wrapped = wrap_text(text, 5, len)
        self.assertIn("\n\n", wrapped)
        self.assertEqual(wrapped.replace("\n", ""), text.replace("\n", ""))
        self.assertTrue(all(len(line) <= 5 for line in wrapped.split("\n")))
        self.assertFalse(any(line.startswith("。") for line in wrapped.split("\n")))

    def test_word_boundary_without_losing_spaces(self):
        self.assertEqual(wrap_text("hello world", 7, len), "hello \nworld")

    def test_combining_and_emoji_sequences_are_not_split(self):
        text = "a\u0301b👩\u200d💻🇯🇵"
        result = wrap_text(text, 3, lambda value: len(value.replace("\u0301", "")))
        self.assertIn("a\u0301", result)
        self.assertIn("👩\u200d💻", result)
        self.assertIn("🇯🇵", result)
        self.assertEqual(result.replace("\n", ""), text)

    def test_glyph_wider_than_available_space_fails(self):
        with self.assertRaises(LayoutError):
            wrap_text("字", 1, lambda _text: 20)

    def test_locales_have_identical_keys_and_placeholders(self):
        import string

        ja = json.loads((PLUGIN / "locale" / "ja.json").read_text(encoding="utf-8"))
        en = json.loads((PLUGIN / "locale" / "en.json").read_text(encoding="utf-8"))
        self.assertEqual(ja.keys(), en.keys())

        def fields(value):
            return {field for _, field, _, _ in string.Formatter().parse(value) if field}

        for key in ja:
            self.assertEqual(fields(ja[key]), fields(en[key]), key)
        outline = json.loads(
            (PLUGIN.parent / "serif-text-outline" / "messages.json").read_text(encoding="utf-8")
        )
        self.assertEqual(outline["ja"].keys(), outline["en"].keys())
        for key in outline["ja"]:
            self.assertEqual(fields(outline["ja"][key]), fields(outline["en"][key]), key)


if __name__ == "__main__":
    unittest.main()
