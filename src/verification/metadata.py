"""核验发布清单、命名、样式标记与变量字体表"""

from typing import Any, cast

from fontTools.ttLib import TTFont

import lib as sources
import noto
from lib import (
	DIST,
	SOURCES,
	complete_font_path,
	iter_styles,
	style_name,
)

from .geometry import require


def check_release_metadata(font, label: str) -> None:
	"""确认字体不嵌入发布版本且保留稳定的唯一标识"""
	require(
		not any(record.nameID == 5 for record in font["name"].names),
		f"Unexpected version record: {label}",
	)
	identifiers = [record for record in font["name"].names if record.nameID == 3]
	require(bool(identifiers), f"Missing font identifier: {label}")
	for record in identifiers:
		require(record.toUnicode().startswith("SHA1;"), f"Font identifier: {label}")
	head = cast(Any, font["head"])
	require(head.fontRevision == 0, f"Font revision: {label}")


def check_manifest(manifest):
	"""核验来源哈希以及发布家族样式的完整覆盖"""
	require(manifest["upstream"] == noto.inputs(), "Noto lock changed")
	require("version" not in manifest, "Unexpected manifest release version")
	require(
		manifest["sources_sha256"] == sources.source_hashes(), "Source hashes changed"
	)
	expected_styles = {
		(
			config["complete"],
			"italic" if italic else "normal",
			str(complete_font_path(config, italic).relative_to(DIST)),
		)
		for _, config, italic in iter_styles()
	}
	require(
		len(manifest["fonts"]) == len(expected_styles)
		and {
			(entry["family"], entry["style"], entry["file"])
			for entry in manifest["fonts"]
		}
		== expected_styles,
		"Manifest style coverage",
	)
	source_otfs = [
		SOURCES / name for name in manifest["sources_sha256"] if name.endswith(".otf")
	]
	require(len(source_otfs) == 7, f"Unexpected upstream OTF count: {len(source_otfs)}")
	for path in source_otfs:
		with TTFont(path) as font:
			require(
				font.sfntVersion == "OTTO"
				and {"CFF2", "HVAR", "fvar"} <= set(font.keys())
				and not ({"glyf", "gvar", "loca"} & set(font.keys())),
				f"Unexpected upstream font format: {path.name}",
			)


def check_font(font, key, config, italic, family_jobs) -> str:
	"""核验一个家族样式的元数据并返回PostScript名称"""
	label = f"{key} {'Italic' if italic else 'Roman'}"
	require(
		[
			(axis.axisTag, axis.minValue, axis.defaultValue, axis.maxValue)
			for axis in font["fvar"].axes
		]
		== [("wght", config["minimum"], 400, 900), ("wdth", 62.5, 100, 100)],
		f"Axis ranges: {key}",
	)
	require(len(font["fvar"].instances) == len(family_jobs), f"Instance count: {key}")
	require(
		{
			tuple(sorted(instance.coordinates.items()))
			for instance in font["fvar"].instances
		}
		== {
			tuple(sorted({"wght": job["weight"], "wdth": job["width"]}.items()))
			for job in family_jobs
		},
		f"Instance coverage: {key}",
	)
	require(
		font.sfntVersion == "OTTO"
		and "CFF2" in font
		and "HVAR" in font
		and "STAT" in font
		and not ({"glyf", "gvar", "loca"} & set(font.keys())),
		f"Missing variation tables: {key}",
	)
	check_release_metadata(font, label)
	head = cast(Any, font["head"])
	for name_id in (1, 4, 6, 16, 25):
		debug_name = font["name"].getDebugName(name_id)
		if debug_name is None:
			raise AssertionError(f"Missing name record: {key} {name_id}")
		require(debug_name.startswith("Sha1"), f"Derived naming: {key} {name_id}")
	os2 = cast(Any, font["OS/2"])
	require(os2.version >= 4, f"OS/2 version: {label}")
	require(
		os2.fsType == 0 and bool(os2.fsSelection & 1) == italic,
		f"Embedding/italic flags: {label}",
	)
	require(
		bool(os2.fsSelection & 0x40) != italic and bool(head.macStyle & 2) == italic,
		f"Regular/mac italic flags: {label}",
	)
	if not italic:
		require(
			bool(os2.ulUnicodeRange2 & (1 << (59 - 32)))
			and bool(os2.ulCodePageRange1 & (1 << 18)),
			f"Missing CJK OS/2 ranges: {label}",
		)
	require(
		font["name"].getDebugName(1) == config["complete"]
		and font["name"].getDebugName(2) == ("Italic" if italic else "Regular")
		and font["name"].getDebugName(16) == config["complete"],
		f"Style linking: {label}",
	)
	post = cast(Any, font["post"])
	if key == "mono":
		require(
			not post.isFixedPitch and os2.panose.bProportion != 9,
			"IDE fixed-pitch flags",
		)
	hhea = cast(Any, font["hhea"])
	require(
		post.italicAngle == family_jobs[0]["italic_angle"]
		and (post.italicAngle < 0) == italic,
		f"Italic angle: {label}",
	)
	require(
		(hhea.caretSlopeRise, hhea.caretSlopeRun)
		== (family_jobs[0]["caret_slope_rise"], family_jobs[0]["caret_slope_run"]),
		f"Caret slope: {label}",
	)
	stat = font["STAT"].table
	require(
		[axis.AxisTag for axis in stat.DesignAxisRecord.Axis]
		== ["wght", "wdth", "ital"],
		f"STAT style axes: {label}",
	)
	style_values = [
		value for value in stat.AxisValueArray.AxisValue if value.AxisIndex == 2
	]
	require(
		len(style_values) == 1 and style_values[0].Value == int(italic),
		f"STAT italic value: {label}",
	)
	has_italic = bool(config["italic_codepoints"])
	expected_link = 1 if (not italic and has_italic) else None
	require(
		getattr(style_values[0], "LinkedValue", None) == expected_link,
		f"STAT italic link: {label}",
	)
	regular_values = [
		value
		for value in stat.AxisValueArray.AxisValue
		if value.AxisIndex == 0 and value.Value == 400
	]
	require(
		len(regular_values) == 1
		and getattr(regular_values[0], "LinkedValue", None) == 700,
		f"STAT weight link: {label}",
	)
	name = font["name"].getDebugName(6)
	require(bool(name), f"Missing PostScript name: {label}")
	for instance in font["fvar"].instances:
		expected_name = style_name(
			instance.coordinates["wght"], instance.coordinates["wdth"], italic
		)
		require(
			font["name"].getDebugName(instance.subfamilyNameID) == expected_name,
			f"Named instance style: {label}",
		)
	return name
