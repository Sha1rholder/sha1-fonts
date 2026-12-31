"""把轮廓JSON转换为静态母版并检查点序兼容性"""

import json
import math
from pathlib import Path
from typing import Any, cast

from fontTools.fontBuilder import FontBuilder
from fontTools.misc.roundTools import otRound
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.pointPen import PointToSegmentPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont

from lib import (
	BACKTICK_SIDE,
	EPOCH,
	BuildJob,
	FamilyConfig,
	modified_codepoints,
)

from . import terminal


def fit_hyphen(entry, original, job, fixed):
	"""按同一轴位置加号的浮点轮廓宽度延长连字符，保留斜体端点的倾角"""
	glyphs = original.getGlyphSet(
		location={"wght": job["weight"], "wdth": job["width"]}
	)
	plus = glyphs[original.getBestCmap()[0x2B]]
	pen = BoundsPen(glyphs)
	plus.draw(pen)
	assert pen.bounds is not None
	width = pen.bounds[2] - pen.bounds[0]
	advance = terminal.CELL if fixed else plus.width
	(contour,) = entry["contours"]
	left, right = min(p[0] for p in contour), max(p[0] for p in contour)
	for point in contour:
		if point[0] < (left + right) / 2:
			point[0] += (advance - width) / 2 - left
		else:
			point[0] += (advance + width) / 2 - right
		point[1] = otRound(point[1])
	entry["width"] = otRound(advance)


def draw_contours(contours, pen):
	"""把FontForge闭合轮廓翻转为PostScript方向，保留所有三次控制点"""
	points = PointToSegmentPen(pen)
	for contour in contours:
		points.beginPath()
		for i in reversed(range(len(contour))):
			x, y, on_curve = contour[i]
			line = contour[(i + 1) % len(contour)][2]
			points.addPoint((x, y), ("line" if line else "curve") if on_curve else None)
		points.endPath()


def make_glyph(contours, *, round_tolerance=0.5):
	pen = T2CharStringPen(None, None, roundTolerance=round_tolerance, CFF2=True)
	draw_contours(contours, pen)
	# 各母版须保留相同的操作符，不能按单个母版的位置简化水平、垂直线
	return pen.getCharString(optimize=False)


def backtick_triangle(contours, italic_angle):
	"""按指定边长绘制倒置正三角形，沿用供体外框中心和倾角"""
	box = BoundsPen(None)
	draw_contours(contours, box)
	assert box.bounds is not None
	left, bottom, right, top = box.bounds
	x, y = (left + right) / 2, (bottom + top) / 2
	half_side = BACKTICK_SIDE / 2
	half_height = half_side * math.sqrt(3) / 2
	# 以顶边为轴做水平错切，保持外框中心和填充面积不变
	tip_x = x - 2 * half_height * math.tan(math.radians(-italic_angle))
	return [
		[
			(x - half_side, y + half_height, True),
			(x + half_side, y + half_height, True),
			(tip_x, y - half_height, True),
		]
	]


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
		if cp == 0x2D:
			fit_hyphen(entry, original, job, config.get("terminal", False))
		elif config.get("terminal"):
			terminal.fit_master(cp, entry)
		contours = entry["contours"]
		if cp == 0x60:
			contours = backtick_triangle(contours, job["italic_angle"])
		glyph = make_glyph(contours, round_tolerance=0 if cp in (0x2D, 0x60) else 0.5)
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
