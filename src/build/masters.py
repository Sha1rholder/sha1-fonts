"""把轮廓JSON转换为静态母版并检查点序兼容性"""

import json
from pathlib import Path
from typing import Any, cast

from fontTools.fontBuilder import FontBuilder
from fontTools.misc.roundTools import otRound
from fontTools.pens.pointPen import PointToSegmentPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont

from lib import (
	EPOCH,
	BuildJob,
	FamilyConfig,
	modified_codepoints,
)

from . import terminal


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
	"""建立仅供插值和验证使用的静态母版"""
	data = json.loads(Path(job["output"]).read_text(encoding="ascii"))
	cmap = {
		cp: f"uni{cp:04X}" for cp in sorted(modified_codepoints(config, job["italic"]))
	}
	glyphs = {".notdef": make_glyph([])}
	metrics = {".notdef": (0, 0)}
	for cp, name in cmap.items():
		entry = data[str(cp)]
		if config.get("terminal"):
			terminal.fit_master(cp, entry)
		glyph = make_glyph(entry["contours"])
		glyphs[name] = glyph
		metrics[name] = (entry["width"], 0)
	original_head = cast(Any, original["head"])
	fb = FontBuilder(original_head.unitsPerEm, isTTF=False)
	fb.setupGlyphOrder(list(glyphs))
	fb.setupCharacterMap(cmap)
	fb.setupCFF2(glyphs)
	for name in cmap.values():
		box = glyphs[name].calcBounds(None)
		metrics[name] = (metrics[name][0], otRound(box[0]) if box else 0)
	fb.setupHorizontalMetrics(metrics)
	hhea = cast(Any, original["hhea"])
	fb.setupHorizontalHeader(
		ascent=hhea.ascent,
		descent=hhea.descent,
		lineGap=hhea.lineGap,
		caretSlopeRise=job["caret_slope_rise"],
		caretSlopeRun=job["caret_slope_run"],
	)
	fb.setupMaxp()
	head = cast(Any, fb.font["head"])
	head.created = head.modified = EPOCH
	fb.font.recalcTimestamp = False
	return fb.font
