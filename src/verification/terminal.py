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
from .latin import check_hyphen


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
		expected = 2 * CELL if chr(cp) in "、。，：；！？（）" else CELL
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
	"""逐点对照已独立核验的IDE轮廓，核验固定字格内的位移与缩放"""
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
			check_hyphen(font, location)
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
						233
						if cp == 0xFF08
						else 300
						if cp == 0xFF09
						else PUNCTUATION_RIGHT_SHIFT["terminal"]
						- PUNCTUATION_RIGHT_SHIFT["mono"]
					)
				if cp == 0x2014:
					line = contour_glyph(actual, 0)
					for (x, y), (u, v) in zip(
						line.coordinates,
						contour_glyph(expected, 0).coordinates,
						strict=True,
					):
						offset = 2 * shift if u > source[original].width / 2 else 0
						require(
							0 <= x <= CELL and abs(x - u - offset) <= 1.1 and y == v,
							label,
						)
					compare_points(
						contour_glyph(actual, 1),
						contour_glyph(expected, 1),
						shift,
						label,
					)
				elif cp == 0x2026:
					for center, dot, original_dot in zip(
						(CELL / 6, CELL / 2, 5 * CELL / 6),
						ordered_dots(actual),
						ordered_dots(expected),
						strict=True,
					):
						left, _, right, _ = contour_bounds(dot, 0)
						require(abs((left + right) / 2 - center) <= 1, label)
						require(
							center - CELL / 6 < left < right < center + CELL / 6, label
						)
						x0, y0, x1, y1 = contour_bounds(original_dot, 0)
						cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
						for (x, y), (u, v) in zip(
							dot.coordinates, original_dot.coordinates, strict=True
						):
							require(
								abs(x - center - (u - cx) * 0.8) <= 1.5
								and abs(y - cy - (v - cy) * 0.8) <= 1.1,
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
