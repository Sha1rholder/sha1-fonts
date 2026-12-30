"""核验完整字体的来源覆盖、变量轮廓及无需回退的映射"""

import hashlib
from itertools import product

from fontTools.ttLib import TTFont

from lib import (
	WEIGHTS,
	WIDTHS,
	FamilyConfig,
	complete_font_path,
	font_path,
	variable_path,
)

from .geometry import best_cmap, outline, require
from .metadata import check_release_metadata


def verify_complete_family(config: FamilyConfig, italic: bool) -> dict:
	"""核验完整字体覆盖、元数据及三类来源在变量轴上的结果"""
	path = complete_font_path(config, italic)
	with (
		TTFont(path, checkChecksums=2, recalcTimestamp=False) as complete,
		TTFont(variable_path(config["source"], italic), recalcTimestamp=False) as base,
		TTFont(font_path(config, italic), recalcTimestamp=False) as patch,
	):
		expected = dict(best_cmap(base))
		if not italic:
			with TTFont(variable_path(config["cjk"]), recalcTimestamp=False) as cjk:
				for codepoint, name in best_cmap(cjk).items():
					expected.setdefault(codepoint, name)
			expected.update(best_cmap(patch))
		_require_metadata(complete, config, italic)
		check_release_metadata(complete, config["complete"])
		require(
			set(best_cmap(complete)) == set(expected),
			f"Complete coverage: {config['complete']} {italic}",
		)
		for codepoint in best_cmap(patch):
			_sample_matches(complete, patch, codepoint, config, tolerance=0.1)
		_sample_matches(complete, base, 0x41, config, tolerance=1)
		if not italic:
			with TTFont(variable_path(config["cjk"])) as cjk:
				for codepoint in map(ord, "中文漢"):
					_sample_matches(complete, cjk, codepoint, config, tolerance=1)
	report = {
		"family": config["complete"],
		"style": "italic" if italic else "normal",
		"glyphs": complete["maxp"].numGlyphs,
		"codepoints": len(best_cmap(complete)),
		"bytes": path.stat().st_size,
		"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
	}
	print(
		f"Verified {config['complete']} {'Italic' if italic else 'Roman'}: {report['codepoints']} codepoints",
		flush=True,
	)
	return report


def _require_metadata(font: TTFont, config: FamilyConfig, italic: bool) -> None:
	"""确认完整字体保留两个可变轴并以独立家族名发布"""
	require(
		[
			(axis.axisTag, axis.minValue, axis.defaultValue, axis.maxValue)
			for axis in font["fvar"].axes
		]
		== [("wght", config["minimum"], 400, 900), ("wdth", 62.5, 100, 100)],
		f"Complete axes: {config['complete']}",
	)
	require(
		font.sfntVersion == "OTTO"
		and "CFF2" in font
		and "STAT" in font
		and "HVAR" in font,
		f"Complete variation tables: {config['complete']}",
	)
	require(
		font["name"].getDebugName(1) == config["complete"]
		and font["name"].getDebugName(2) == ("Italic" if italic else "Regular"),
		f"Complete naming: {config['complete']}",
	)


def _sample_matches(complete, source, codepoint, config, tolerance):
	"""直接在指定轴位置比较CFF2轮廓与HVAR步进"""
	name = best_cmap(complete)[codepoint]
	original = best_cmap(source)[codepoint]
	axes = {a.axisTag for a in source["fvar"].axes}
	positions = (
		product((w for w in WEIGHTS if w >= config["minimum"]), WIDTHS)
		if codepoint in (0x2A, 0x2D)
		else product((config["minimum"], 400, 900), (100,))
	)
	for weight, width in positions:
		location = {"wght": weight, "wdth": width}
		reference = {k: v for k, v in location.items() if k in axes}
		actual = outline(complete, name, location)
		expected = outline(source, original, reference)
		label = f"{config['complete']} {codepoint:04X} {location}"
		require(
			actual.flags == expected.flags
			and actual.endPtsOfContours == expected.endPtsOfContours
			and all(
				abs(a - b) <= tolerance
				for p, q in zip(actual.coordinates, expected.coordinates)
				for a, b in zip(p, q)
			),
			f"Complete source outline: {label}",
		)
		require(
			abs(
				complete.getGlyphSet(location=location)[name].width
				- source.getGlyphSet(location=reference)[original].width
			)
			<= tolerance,
			f"Complete source advance: {label}",
		)
