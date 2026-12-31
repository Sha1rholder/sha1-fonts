"""核验供体样式、斜体覆盖和回退字体的字重表现"""

import math
from copy import deepcopy
from typing import Any, cast

from fontTools.pens.areaPen import AreaPen
from fontTools.varLib.instancer import instantiateVariableFont

import lib as sources
from lib import FAMILIES, QUOTES, SINGLE_QUOTES, complete_font_path, italic_styles

from .geometry import best_cmap, bounds, outline, replace_outline, require

ITALIC_CODEPOINTS = {
	"sans": {0x2A, 0x2D, 0x30, 0x31, 0x4F, 0x60, 0x6C, 0x7C, 0x2014, 0x2026, *QUOTES},
	"serif": {0x2A, 0x2D, 0x30, 0x31, 0x4F, 0x60, 0x7C, 0x2014, 0x2026, *SINGLE_QUOTES},
}
SLANTED_CODEPOINTS = {
	"sans": {0x6C},
	"serif": set(),
	"mono": set(),
}


def check_style_sources(job, base, cjk, quotes):
	"""核对各借用来源的样式选择和预期的直立回退"""
	require(
		set(job["slanted_codepoints"])
		== (SLANTED_CODEPOINTS[job["family"]] if job["italic"] else set()),
		f"Incomplete constructed obliques: {job['family']}",
	)
	for role, font, has_italic in (
		("base", base, job["family"] != "mono"),
		("cjk", cjk, False),
		("quotes", quotes, True),
	):
		if font is not None:
			require(
				bool(font["OS/2"].fsSelection & 1) == (job["italic"] and has_italic),
				f"Wrong donor style: {job['family']} {role}",
			)


def check_italic_coverage(instance, reference, job):
	"""核对斜体覆盖，并防止关键字符退回直立轮廓"""
	require(
		set(best_cmap(instance)) == ITALIC_CODEPOINTS[job["family"]],
		f"Unexpected italic coverage: {job['family']}",
	)
	changed = set()
	for cp in best_cmap(instance):
		if cp not in best_cmap(reference):
			continue
		name = best_cmap(instance)[cp]
		glyph, original = outline(instance, name), outline(reference, name)
		if (
			glyph.coordinates != original.coordinates
			or glyph.endPtsOfContours != original.endPtsOfContours
			or glyph.flags != original.flags
			or instance["hmtx"][name] != reference["hmtx"][name]
		):
			changed.add(cp)
	require(
		(
			{0x30, 0x31, 0x4F, 0x6C}
			if job["family"] == "sans"
			else {0x31}
			if job["family"] == "mono"
			else {0x30, 0x31, 0x4F}
		)
		<= changed,
		f"Missing italic outlines: {job['family']}",
	)


def check_family_latin_styles(key, config, italic):
	"""逐字验证单个样式的拉丁字体内样式和粗体轮廓，保留来源固定线宽的下划线"""
	codepoints = (*range(0x21, 0x7F), *QUOTES)
	font = sources.subset_font(complete_font_path(config, italic), codepoints)
	instances = {
		weight: instantiateVariableFont(
			font, {"wght": weight, "wdth": 100}, inplace=False
		)
		for weight in (400, 700)
	}
	try:
		os2 = cast(Any, font["OS/2"])
		require(
			bool(os2.fsSelection & 1) == italic,
			f"Missing font style: {key} {italic}",
		)
		require(
			all(
				instances[weight]["OS/2"].usWeightClass == weight
				for weight in (400, 700)
			),
			f"Wrong native weight: {key} {italic}",
		)
		cmap = best_cmap(font)
		glyph_sets = {weight: instances[weight].getGlyphSet() for weight in (400, 700)}
		for cp in codepoints:
			require(cp in cmap, f"Missing Latin glyph: {key} {cp:04X}")
			name = cmap[cp]
			if cp == 0x60:
				for instance in instances.values():
					left, _, right, _ = bounds(instance, cp)
					require(
						abs(right - left - sources.BACKTICK_SIDE) < 0.01,
						f"Backtick side: {key}",
					)
				continue
			# 原始Serif下划线跨字重共用轮廓，保留该来源设计
			if cp == 0x5F:
				continue
			areas = []
			for weight in (400, 700):
				pen = AreaPen(glyph_sets[weight])
				glyph_sets[weight][name].draw(pen)
				areas.append(abs(pen.value))
			outlines = [
				outline(instances[weight], name).coordinates for weight in (400, 700)
			]
			require(
				outlines[0] != outlines[1],
				f"Identical regular and bold outlines: {key} {italic} {cp:04X}",
			)
			require(
				areas[1] > areas[0] * 1.01,
				f"Missing bold outline: {key} {italic} {cp:04X} {areas}",
			)
	finally:
		for resource in (*instances.values(), font):
			resource.close()
	return {
		"family": config["complete"],
		"style": "italic" if italic else "normal",
		"glyphs": len(codepoints),
	}


def check_latin_styles():
	"""逐字验证全部家族拉丁字符的字体内样式和粗体轮廓"""
	reports = [
		check_family_latin_styles(key, config, italic)
		for key, config in FAMILIES.items()
		for italic in italic_styles(key)
	]
	print(
		f"Verified Latin styles and bold outlines for 98 Latin glyphs in all {len(reports)} faces",
		flush=True,
	)
	return reports


def upright_geometry(instance, job):
	"""反向展开构建时的倾斜，以独立核验原重绘形状和步进"""
	geometry = deepcopy(instance)
	slope = math.tan(math.radians(-job["italic_angle"]))
	for cp in job["slanted_codepoints"]:
		name = best_cmap(geometry)[cp]
		glyph = outline(geometry, name)
		_, bottom, _, top = bounds(geometry, cp)
		for index, (x, y) in enumerate(glyph.coordinates):
			glyph.coordinates[index] = (x - slope * (y - (bottom + top) / 2), y)
		replace_outline(geometry, name, glyph)
	return geometry
