"""用默认轴位置的字形重现旧设计错误"""

import unittest

from fontTools.ttLib import TTFont

from lib import FAMILIES, TEMP, complete_font_path, variable_path
from verification.custom import check_o
from verification.geometry import best_cmap, outline, replace_outline
from verification.latin import (
	check_asterisk_alignment,
	check_backtick,
	check_ellipsis,
	check_em_dash,
	check_hyphen,
	check_one,
	check_zero,
)
from verification.punctuation import check_punctuation
from verification.terminal import check_metrics

CJK_REGULAR = TEMP / "sans/normal/cjk-400.otf"


class GlyphTests(unittest.TestCase):
	def test_original_backtick(self):
		with (
			TTFont(variable_path("Noto_Sans_Mono")) as base,
			self.assertRaisesRegex(AssertionError, "Backtick triangle"),
		):
			check_backtick(base, base, "original")

	def test_upright_backtick_in_italic(self):
		with (
			TTFont(complete_font_path(FAMILIES["sans"], italic=True)) as font,
			TTFont(variable_path("Noto_Sans", italic=True)) as base,
		):
			name = best_cmap(font)[0x60]
			glyph = outline(font, name)
			left, tip, right = sorted(glyph.coordinates)
			glyph.coordinates[glyph.coordinates.index(tip)] = (
				(left[0] + right[0]) / 2,
				tip[1],
			)
			replace_outline(font, name, glyph)
			with self.assertRaisesRegex(
				AssertionError, "Backtick inverted equilateral"
			):
				check_backtick(font, base, "upright in italic")

	def test_oversized_backtick(self):
		with (
			TTFont(complete_font_path(FAMILIES["serif"], italic=True)) as font,
			TTFont(variable_path("Noto_Serif", italic=True)) as base,
		):
			name = best_cmap(font)[0x60]
			glyph = outline(font, name)
			left, _, right = sorted(glyph.coordinates)
			x0 = (left[0] + right[0]) / 2
			y0 = (glyph.yMin + glyph.yMax) / 2
			glyph.coordinates = [
				(x0 + 1.1 * (x - x0), y0 + 1.1 * (y - y0)) for x, y in glyph.coordinates
			]
			replace_outline(font, name, glyph)
			with self.assertRaisesRegex(AssertionError, "Backtick side"):
				check_backtick(font, base, "oversized")

	def test_original_mono_hyphen(self):
		with (
			TTFont(variable_path("Noto_Sans_Mono")) as base,
			self.assertRaisesRegex(AssertionError, "Hyphen width"),
		):
			check_hyphen(base, {"wght": 400, "wdth": 100})

	def test_shifted_hyphen(self):
		with TTFont(complete_font_path(FAMILIES["sans"], italic=True)) as font:
			name = best_cmap(font)[0x2D]
			glyph = outline(font, name)
			glyph.coordinates = [(x + 2, y) for x, y in glyph.coordinates]
			replace_outline(font, name, glyph)
			with self.assertRaisesRegex(AssertionError, "Hyphen centering"):
				check_hyphen(font, {"wght": 400, "wdth": 100})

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
			TTFont(complete_font_path(FAMILIES["mono"])) as mono,
			TTFont(variable_path("Noto_Sans")) as sans,
			self.assertRaisesRegex(AssertionError, "Source .* changed"),
		):
			check_zero(mono, sans, "sans", "wrong donor")

	def test_changed_serif_foot(self):
		with (
			TTFont(complete_font_path(FAMILIES["serif"])) as font,
			TTFont(variable_path("Noto_Serif")) as base,
		):
			glyph = outline(font, best_cmap(font)[0x31])
			points = glyph.coordinates
			for index, (x, y) in enumerate(points):
				if y < 100:
					points[index] = (x + 20, y)
			replace_outline(font, best_cmap(font)[0x31], glyph)
			with self.assertRaisesRegex(AssertionError, "Source outline was changed"):
				check_one(font, base, "serif", "changed foot")

	def test_shifted_em_dash_dot(self):
		with (
			TTFont(complete_font_path(FAMILIES["mono"])) as font,
			TTFont(variable_path("Noto_Sans")) as base,
		):
			glyph = outline(font, best_cmap(font)[0x2014])
			for index in range(glyph.endPtsOfContours[0] + 1, len(glyph.coordinates)):
				x, y = glyph.coordinates[index]
				glyph.coordinates[index] = (x + 20, y)
			replace_outline(font, best_cmap(font)[0x2014], glyph)
			with self.assertRaisesRegex(AssertionError, "Em dash dot center"):
				check_em_dash(font, base, "shifted dot")

	def test_latin_ellipsis_advance(self):
		with (
			TTFont(variable_path("Noto_Sans_Mono")) as base,
			TTFont(CJK_REGULAR) as cjk,
			self.assertRaisesRegex(AssertionError, "Ellipsis CJK advance"),
		):
			check_ellipsis(base, base, cjk, "original advance")

	def test_oversized_colon(self):
		with (
			TTFont(complete_font_path(FAMILIES["sans"])) as font,
			TTFont(CJK_REGULAR) as cjk,
		):
			glyph = outline(font, best_cmap(font)[0xFF1A])
			ring = glyph.coordinates[: glyph.endPtsOfContours[0] + 1]
			center = (min(ring)[0] + max(ring)[0]) / 2
			for index, (x, y) in enumerate(ring):
				glyph.coordinates[index] = (center + (x - center) * 1.2, y)
			replace_outline(font, best_cmap(font)[0xFF1A], glyph)
			with self.assertRaisesRegex(AssertionError, "Comma-sized punctuation ring"):
				check_punctuation(font, cjk, "oversized colon", 150)

	def test_terminal_variable_advance(self):
		with TTFont(complete_font_path(FAMILIES["terminal"])) as font:
			font["HVAR"].table.VarStore.VarData[0].Item[0][0] = -100
			with self.assertRaisesRegex(AssertionError, "Terminal variable advance"):
				check_metrics(font)

	def test_terminal_punctuation_width(self):
		with TTFont(complete_font_path(FAMILIES["terminal"])) as font:
			name = best_cmap(font)[0xFF1A]
			font["hmtx"][name] = (600, font["hmtx"][name][1])
			with self.assertRaisesRegex(AssertionError, "Terminal symbol advance"):
				check_metrics(font)
