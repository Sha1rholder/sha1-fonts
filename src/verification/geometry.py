"""提供独立于轮廓构建算法的测量与断言"""

from copy import deepcopy

from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.pens.pointPen import (
	PointToSegmentPen,
	ReverseContourPointPen,
	SegmentToPointPen,
)
from fontTools.pens.roundingPen import RoundingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen


class Outline:
	"""以FontForge的绕向记录三次轮廓，供单轮廓测量和几何变换"""

	def __init__(self):
		self.coordinates = []
		self.flags = []
		self.endPtsOfContours = []

	@property
	def numberOfContours(self):
		return len(self.endPtsOfContours)

	@property
	def yMin(self):
		return min(y for _, y in self.coordinates)

	@property
	def yMax(self):
		return max(y for _, y in self.coordinates)

	def beginPath(self, **kwargs):
		pass

	def addPoint(self, pt, segmentType, **kwargs):
		self.coordinates.append(pt)
		self.flags.append(segmentType is not None)

	def endPath(self):
		self.endPtsOfContours.append(len(self.coordinates) - 1)

	def draw(self, pen, reverse=False):
		points = PointToSegmentPen(pen)
		if reverse:
			points = ReverseContourPointPen(points)
		start = 0
		for end in self.endPtsOfContours:
			points.beginPath()
			for i in range(start, end + 1):
				line = self.flags[i - 1 if i > start else end]
				points.addPoint(
					self.coordinates[i],
					("line" if line else "curve") if self.flags[i] else None,
				)
			points.endPath()
			start = end + 1


def outline(font, name, location=None):
	result = Outline()
	font.getGlyphSet(location=location)[name].draw(
		RoundingPen(
			SegmentToPointPen(ReverseContourPointPen(result), guessSmooth=False),
			roundFunc=lambda v: round(v, 6),
		)
	)
	return result


def replace_outline(font, name, glyph):
	"""将验证所需的几何变换写回内存中的CFF2副本"""
	pen = T2CharStringPen(None, None, roundTolerance=0, CFF2=True)
	glyph.draw(pen, reverse=True)
	strings = font["CFF2"].cff.topDictIndex[0].CharStrings
	strings[name] = pen.getCharString(private=strings[name].private, optimize=False)


def require(condition, message):
	"""在核验失败时给出可定位的错误"""
	if not condition:
		raise AssertionError(message)


def best_cmap(font):
	"""返回字体的Unicode映射，缺失时立即报告无效字体"""
	cmap = font.getBestCmap()
	if cmap is None:
		raise ValueError("Font has no Unicode cmap")
	return cmap


def bounds(font, codepoint):
	"""测量字形的实际曲线边界"""
	glyph_set = font.getGlyphSet()
	pen = BoundsPen(glyph_set)
	glyph_set[best_cmap(font)[codepoint]].draw(pen)
	return pen.bounds


def contour_bounds(glyph, index):
	"""测量指定轮廓的坐标边界"""
	pen = BoundsPen(None)
	contour_glyph(glyph, index).draw(pen)
	return pen.bounds


def contour_area(glyph, index):
	"""积分计算单个三次轮廓的实际填充面积"""
	pen = AreaPen()
	contour_glyph(glyph, index).draw(pen)
	return abs(pen.value)


def contour_glyph(glyph, index):
	"""提取单个轮廓供独立核验来源节点和拓扑"""
	start = glyph.endPtsOfContours[index - 1] + 1 if index else 0
	end = glyph.endPtsOfContours[index] + 1
	result = deepcopy(glyph)
	result.coordinates = glyph.coordinates[start:end]
	result.flags = glyph.flags[start:end]
	result.endPtsOfContours = [end - start - 1]
	return result


def ink_at(font, codepoint, x, y):
	"""避开节点射线退化并验证指定位置是实心还是字腔"""
	glyph_set = font.getGlyphSet()
	pen = PointInsidePen(glyph_set, (x + 0.03125, y + 0.0625))
	glyph_set[best_cmap(font)[codepoint]].draw(pen)
	return pen.getResult()


def check_source_points(actual, source, offset_x=0, offset_y=0, scale_x=1, scale_y=1):
	"""核对来源控制点仍存在且只发生预期缩放或平移"""
	for point, flag in zip(source.coordinates, source.flags):
		matches = [
			max(
				abs(candidate[0] - point[0] * scale_x - offset_x),
				abs(candidate[1] - point[1] * scale_y - offset_y),
			)
			for candidate, candidate_flag in zip(actual.coordinates, actual.flags)
			if (candidate_flag & 1) == (flag & 1)
		]
		require(matches and min(matches) <= 1.1, "Source outline was changed")


def check_source_contour(actual, source):
	"""核对独立来源轮廓的控制点及拓扑"""
	require(
		len(actual.coordinates) == len(source.coordinates),
		"Source contour topology was changed",
	)
	check_source_points(actual, source)
