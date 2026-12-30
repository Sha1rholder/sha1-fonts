"""核验Terminal全字库固定步进及与IDE共用的重绘设计"""

from itertools import pairwise, product
from unicodedata import name as unicode_name

from fontTools.ttLib import TTFont

from build.terminal import CELL
from lib import (
	FAMILIES,
	PUNCTUATION,
	PUNCTUATION_RIGHT_SHIFT,
	WIDTHS,
	complete_font_path,
	family_weights,
)

from .geometry import best_cmap, contour_bounds, contour_glyph, outline, require


def check_metrics(font):
	"""字体内每个字形都必须落在固定字格上，包含未编码替换字形"""
	os2 = font["OS/2"]
	require(
		font["post"].isFixedPitch == 1
		and os2.panose.bFamilyType == 2
		and os2.panose.bProportion == 9
		and os2.xAvgCharWidth == CELL,
		"Terminal fixed-pitch metadata",
	)
	metrics = font["hmtx"].metrics
	for name in font.getGlyphOrder():
		require(metrics[name][0] in (0, CELL, 2 * CELL), f"Terminal advance: {name}")
	require(
		all(
			not any(row)
			for data in font["HVAR"].table.VarStore.VarData
			for row in data.Item
		),
		"Terminal variable advance",
	)
	cmap = best_cmap(font)
	for cp in FAMILIES["terminal"]["codepoints"]:
		expected = 2 * CELL if chr(cp) in "—…、。，：；！？" else CELL
		require(metrics[cmap[cp]][0] == expected, f"Terminal symbol advance: {cp:04X}")
	for width, chars in (
		(0, "\u0301\u200b\u200d"),
		(CELL, " Aaz9─│→ｱﾡ"),
		(2 * CELL, "中文漢字あアＡ　★⸻"),
	):
		for char in chars:
			require(metrics[cmap[ord(char)]][0] == width, f"Terminal cell: {char}")
	for cp, name in cmap.items():
		if unicode_name(chr(cp), "").startswith(
			("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
		):
			require(metrics[name][0] == 2 * CELL, f"Terminal Han advance: {cp:04X}")


def check_grid(font, jobs):
	"""逐点对照已独立核验的IDE轮廓，仅允许固定字格所需的水平位移"""
	check_metrics(font)
	weights = family_weights(FAMILIES["terminal"])
	midpoints = list(
		product(
			[(a + b) / 2 for a, b in pairwise(weights)],
			[(a + b) / 2 for a, b in pairwise(WIDTHS)],
		)
	)
	positions = [(job["weight"], job["width"]) for job in jobs]
	with TTFont(complete_font_path(FAMILIES["mono"])) as ide:
		for weight, width in positions + midpoints:
			location = {"wght": weight, "wdth": width}
			source = ide.getGlyphSet(location=location)
			for cp in jobs[0]["codepoints"]:
				name = best_cmap(font)[cp]
				original = best_cmap(ide)[cp]
				actual = outline(font, name, location)
				expected = outline(ide, original, location)
				label = f"Terminal outline: {cp:04X} {location}"
				require(
					actual.flags == expected.flags
					and actual.endPtsOfContours == expected.endPtsOfContours,
					label,
				)
				shift = (font["hmtx"][name][0] - source[original].width) / 2
				if cp in PUNCTUATION:
					shift = (
						0
						if cp in (0xFF08, 0xFF09)
						else PUNCTUATION_RIGHT_SHIFT["terminal"]
						- PUNCTUATION_RIGHT_SHIFT["mono"]
					)
				if cp == 0x2026:
					for center, dot, original_dot in zip(
						(CELL / 3, CELL, 5 * CELL / 3),
						ordered_dots(actual),
						ordered_dots(expected),
						strict=True,
					):
						left, _, right, _ = contour_bounds(dot, 0)
						require(abs((left + right) / 2 - center) <= 1, label)
						original_left, _, original_right, _ = contour_bounds(
							original_dot, 0
						)
						compare_points(
							dot,
							original_dot,
							center - (original_left + original_right) / 2,
							label,
						)
				else:
					compare_points(actual, expected, shift, label)
	return len(midpoints)


def ordered_dots(glyph):
	return sorted(
		(contour_glyph(glyph, i) for i in range(glyph.numberOfContours)),
		key=lambda dot: contour_bounds(dot, 0)[0],
	)


def compare_points(actual, expected, shift, label):
	for (x, y), (u, v) in zip(actual.coordinates, expected.coordinates, strict=True):
		require(abs(x - u - shift) <= 1.1 and y == v, label)
