"""用默认轴位置的字形重现旧设计错误"""

import unittest

from fontTools.ttLib import TTFont

from lib import FAMILIES, font_path, static_path, variable_path
from verification.custom import check_o
from verification.geometry import best_cmap
from verification.latin import (
	check_asterisk_alignment,
	check_ellipsis,
	check_em_dash,
	check_one,
	check_zero,
)
from verification.punctuation import check_punctuation

CJK_REGULAR = static_path("Noto_Sans_SC", 400)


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
			points = patch["glyf"][best_cmap(patch)[0x31]].coordinates
			for index, (x, y) in enumerate(points):
				if y < 100:
					points[index] = (x + 20, y)
			with self.assertRaisesRegex(AssertionError, "Source outline was changed"):
				check_one(patch, base, "serif", "changed foot")

	def test_shifted_em_dash_dot(self):
		with (
			TTFont(font_path(FAMILIES["mono"])) as patch,
			TTFont(variable_path("Noto_Sans")) as base,
		):
			glyph = patch["glyf"][best_cmap(patch)[0x2014]]
			for index in range(glyph.endPtsOfContours[0] + 1, len(glyph.coordinates)):
				x, y = glyph.coordinates[index]
				glyph.coordinates[index] = (x + 20, y)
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
			glyph = patch["glyf"][best_cmap(patch)[0xFF1A]]
			ring = glyph.coordinates[: glyph.endPtsOfContours[0] + 1]
			center = (min(ring)[0] + max(ring)[0]) / 2
			for index, (x, y) in enumerate(ring):
				glyph.coordinates[index] = (center + (x - center) * 1.2, y)
			with self.assertRaisesRegex(AssertionError, "Comma-sized punctuation ring"):
				check_punctuation(patch, cjk, "oversized colon")
