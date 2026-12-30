"""用默认轴位置的字形重现旧设计错误"""

import unittest

from fontTools.ttLib import TTFont

from lib import FAMILIES, TEMP, font_path, variable_path
from verification.custom import check_o
from verification.geometry import best_cmap, outline, replace_outline
from verification.latin import (
	check_asterisk_alignment,
	check_ellipsis,
	check_em_dash,
	check_one,
	check_zero,
)
from verification.punctuation import check_punctuation

CJK_REGULAR = TEMP / "sans/normal/cjk-400.otf"


class GlyphTests(unittest.TestCase):
	def test_original_asterisk(self):
		with (
			TTFont(variable_path("Noto_Sans")) as base,
			self.assertRaisesRegex(AssertionError, "Asterisk alignment"),
		):
			check_asterisk_alignment(base, "original")

	def test_plain_o(self):
		with (
			TTFont(variable_path("Noto_Serif")) as base,
			self.assertRaisesRegex(AssertionError, "O diagonal terminals"),
		):
			check_o(base, base, "plain bowl")

	def test_wrong_zero_donor(self):
		with (
			TTFont(font_path(FAMILIES["mono"])) as mono,
			TTFont(variable_path("Noto_Sans")) as sans,
			self.assertRaisesRegex(AssertionError, "Source .* changed"),
		):
			check_zero(mono, sans, "sans", "wrong donor")

	def test_changed_serif_foot(self):
		with (
			TTFont(font_path(FAMILIES["serif"])) as patch,
			TTFont(variable_path("Noto_Serif")) as base,
		):
			glyph = outline(patch, best_cmap(patch)[0x31])
			points = glyph.coordinates
			for index, (x, y) in enumerate(points):
				if y < 100:
					points[index] = (x + 20, y)
			replace_outline(patch, best_cmap(patch)[0x31], glyph)
			with self.assertRaisesRegex(AssertionError, "Source outline was changed"):
				check_one(patch, base, "serif", "changed foot")

	def test_shifted_em_dash_dot(self):
		with (
			TTFont(font_path(FAMILIES["mono"])) as patch,
			TTFont(variable_path("Noto_Sans")) as base,
		):
			glyph = outline(patch, best_cmap(patch)[0x2014])
			for index in range(glyph.endPtsOfContours[0] + 1, len(glyph.coordinates)):
				x, y = glyph.coordinates[index]
				glyph.coordinates[index] = (x + 20, y)
			replace_outline(patch, best_cmap(patch)[0x2014], glyph)
			with self.assertRaisesRegex(AssertionError, "Em dash dot center"):
				check_em_dash(patch, base, "shifted dot")

	def test_latin_ellipsis_advance(self):
		with (
			TTFont(variable_path("Noto_Sans_Mono")) as base,
			TTFont(CJK_REGULAR) as cjk,
			self.assertRaisesRegex(AssertionError, "Ellipsis CJK advance"),
		):
			check_ellipsis(base, base, cjk, "original advance")

	def test_oversized_colon(self):
		with (
			TTFont(font_path(FAMILIES["sans"])) as patch,
			TTFont(CJK_REGULAR) as cjk,
		):
			glyph = outline(patch, best_cmap(patch)[0xFF1A])
			ring = glyph.coordinates[: glyph.endPtsOfContours[0] + 1]
			center = (min(ring)[0] + max(ring)[0]) / 2
			for index, (x, y) in enumerate(ring):
				glyph.coordinates[index] = (center + (x - center) * 1.2, y)
			replace_outline(patch, best_cmap(patch)[0xFF1A], glyph)
			with self.assertRaisesRegex(AssertionError, "Comma-sized punctuation ring"):
				check_punctuation(patch, cjk, "oversized colon")
