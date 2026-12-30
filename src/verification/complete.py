"""核验完整字体的来源覆盖、变量轮廓及无需回退的映射"""

from itertools import product

from fontTools.ttLib import TTFont

from lib import (
	WEIGHTS,
	WIDTHS,
	modified_codepoints,
	variable_path,
)

from .geometry import best_cmap, outline, require


def check_sources(complete, base, config, italic):
	"""核验完整字体的字符并集与两类供体的轮廓和步进"""
	expected = set(best_cmap(base)) | set(modified_codepoints(config, italic))
	fixed = config.get("terminal")
	_sample_matches(
		complete, base, 0x41, config, tolerance=1, cell=600 if fixed else None
	)
	if not italic:
		with TTFont(variable_path(config["cjk"])) as cjk:
			expected.update(best_cmap(cjk))
			for codepoint in map(ord, "中文漢"):
				_sample_matches(
					complete,
					cjk,
					codepoint,
					config,
					tolerance=1,
					cell=1200 if fixed else None,
				)
	require(
		set(best_cmap(complete)) == expected,
		f"Complete coverage: {config['complete']} {italic}",
	)


def _sample_matches(complete, source, codepoint, config, tolerance, *, cell=None):
	"""直接在指定轴位置比较CFF2轮廓与HVAR步进"""
	name = best_cmap(complete)[codepoint]
	original = best_cmap(source)[codepoint]
	axes = {a.axisTag for a in source["fvar"].axes}
	positions = (
		product((w for w in WEIGHTS if w >= config["minimum"]), WIDTHS)
		if cell == 600
		else product((config["minimum"], 400, 900), (100,))
	)
	for weight, width in positions:
		location = {"wght": weight, "wdth": width}
		reference = {k: v for k, v in location.items() if k in axes}
		actual = outline(complete, name, location)
		expected = outline(source, original, reference)
		advance = source.getGlyphSet(location=reference)[original].width
		if cell is not None:
			expected.coordinates = [
				(x + (cell - advance) / 2, y) for x, y in expected.coordinates
			]
			advance = cell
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
			abs(complete.getGlyphSet(location=location)[name].width - advance)
			<= tolerance,
			f"Complete source advance: {label}",
		)
