"""把轮廓JSON转换为静态母版并检查点序兼容性"""

import json
from pathlib import Path
from typing import Any, cast

from fontTools.fontBuilder import FontBuilder
from fontTools.misc.roundTools import otRound
from fontTools.pens.pointPen import PointToSegmentPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont

import lib as sources
from lib import (
	EPOCH,
	BuildJob,
	FamilyConfig,
	patch_codepoints,
	style_name,
)


def make_glyph(contours):
	"""把FontForge闭合轮廓翻转为PostScript方向，保留所有三次控制点"""
	pen = T2CharStringPen(None, None, CFF2=True)
	points = PointToSegmentPen(pen)
	for contour in contours:
		points.beginPath()
		for i in reversed(range(len(contour))):
			x, y, on_curve = contour[i]
			line = contour[(i + 1) % len(contour)][2]
			points.addPoint((x, y), ("line" if line else "curve") if on_curve else None)
		points.endPath()
	# 各母版须保留相同的操作符，不能按单个母版的位置简化水平、垂直线
	return pen.getCharString(optimize=False)


def master_font(job: BuildJob, config: FamilyConfig, original: TTFont) -> TTFont:
	"""建立含正确命名和排版度量的最小静态母版"""
	data = json.loads(Path(job["output"]).read_text(encoding="ascii"))
	cmap = {
		cp: f"uni{cp:04X}" for cp in sorted(patch_codepoints(config, job["italic"]))
	}
	glyphs = {".notdef": make_glyph([])}
	metrics = {".notdef": (0, 0)}
	for cp, name in cmap.items():
		entry = data[str(cp)]
		glyph = make_glyph(entry["contours"])
		glyphs[name] = glyph
		metrics[name] = (entry["width"], 0)
	original_head = cast(Any, original["head"])
	fb = FontBuilder(original_head.unitsPerEm, isTTF=False)
	fb.setupGlyphOrder(list(glyphs))
	fb.setupCharacterMap(cmap)
	fb.setupCFF2(glyphs)
	for name in cmap.values():
		metrics[name] = (metrics[name][0], otRound(glyphs[name].calcBounds(None)[0]))
	fb.setupHorizontalMetrics(metrics)
	hhea = cast(Any, original["hhea"])
	fb.setupHorizontalHeader(
		ascent=hhea.ascent,
		descent=hhea.descent,
		lineGap=hhea.lineGap,
		caretSlopeRise=job["caret_slope_rise"],
		caretSlopeRun=job["caret_slope_run"],
	)
	italic = job["italic"]
	style = style_name(job["weight"], job["width"], italic)
	family = config["patch"]
	ps_name = f"{family.replace(' ', '')}-{style.replace(' ', '')}"
	fb.setupNameTable(
		{
			"familyName": family,
			"styleName": style,
			"typographicFamily": family,
			"typographicSubfamily": style,
			"uniqueFontIdentifier": f"SHA1;{ps_name}",
			"fullName": f"{family} {style}",
			"psName": ps_name,
			"copyright": sources.copyright_text(),
			"manufacturer": "Sha1 font contributors",
			"description": "Minimal Noto-derived glyph patches. Built with FontForge and fontTools.",
			"licenseDescription": "This Font Software is licensed under the SIL Open Font License, Version 1.1.",
			"licenseInfoURL": "https://openfontlicense.org",
		}
	)
	os2 = cast(Any, original["OS/2"])
	fb.setupOS2(
		version=4,
		sTypoAscender=os2.sTypoAscender,
		sTypoDescender=os2.sTypoDescender,
		sTypoLineGap=os2.sTypoLineGap,
		usWinAscent=os2.usWinAscent,
		usWinDescent=os2.usWinDescent,
		sxHeight=os2.sxHeight,
		sCapHeight=os2.sCapHeight,
		usWeightClass=job["weight"],
		usWidthClass={62.5: 2, 75: 3, 87.5: 4, 100: 5}[job["width"]],
		fsSelection=0x81 if italic else 0xC0,
		fsType=0,
		achVendID="SHA1",
	)
	post = cast(Any, original["post"])
	fb.setupPost(
		italicAngle=job["italic_angle"],
		underlinePosition=post.underlinePosition,
		underlineThickness=post.underlineThickness,
	)
	fb.setupMaxp()
	head = cast(Any, fb.font["head"])
	head.created = EPOCH
	head.modified = EPOCH
	head.fontRevision = 0
	head.macStyle = 2 if italic else 0
	fb.font.recalcTimestamp = False
	return fb.font
