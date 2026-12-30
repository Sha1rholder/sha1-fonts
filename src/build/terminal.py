"""将IDE的可变轮廓排入固定的单格和双格"""

from unicodedata import east_asian_width

from fontTools.pens.transformPen import TransformPen

from lib import PUNCTUATION, PUNCTUATION_RIGHT_SHIFT

CELL = 600


def fit_master(cp, entry):
	"""在取整前调整IDE母版，括号恢复为双格并按1000到1200居中对齐"""
	width = entry["width"]
	advance = 2 * CELL if cp in PUNCTUATION else CELL
	contours = entry["contours"]
	if cp == 0x2026:
		# 三个点分别对齐新字格的三等分中心
		contours.sort(key=lambda contour: min(p[0] for p in contour))
	for index, contour in enumerate(contours):
		if cp == 0xFF08:
			# 居中+100后再向左外移200（外侧留白366、内侧留白346）
			offset = 233
		elif cp == 0xFF09:
			# 居中+100后再向右外移200，与左括号镜像对称
			offset = 300
		elif cp in PUNCTUATION:
			offset = (
				PUNCTUATION_RIGHT_SHIFT["terminal"] - PUNCTUATION_RIGHT_SHIFT["mono"]
			)
		elif cp == 0x2014 and index == 0:
			# 仅收短横线，保留两侧留白和第二条轮廓的圆点形状
			for point in contour:
				if point[0] > width / 2:
					point[0] += advance - width
			continue
		elif cp == 0x2026:
			# 等比缩小，避免最粗字重的相邻圆点粘连
			center_x = width * (2 * index + 1) / 6
			ys = [point[1] for point in contour]
			center_y = (min(ys) + max(ys)) / 2
			for point in contour:
				point[0] = (point[0] - center_x) * 0.8 + advance * (2 * index + 1) / 6
				point[1] = (point[1] - center_y) * 0.8 + center_y
			continue
		else:
			offset = (advance - width) / 2
		for point in contour:
			point[0] += offset
	entry["width"] = advance


def cell_width(cp, width):
	"""保留零宽字形，宽字符占两格，半角字符占一格"""
	if not width:
		return 0
	eaw = east_asian_width(chr(cp)) if cp is not None else None
	if eaw in ("W", "F"):
		return 2 * CELL
	if eaw == "H":
		return CELL
	return 2 * CELL if width >= 900 else CELL


def cell_pen(pen, glyph, advance, *, stretch=False):
	"""字格变宽时均分留白，过宽的轮廓缩入格内，制表线保持相接"""
	if not glyph.width or glyph.width == advance:
		return pen
	scale = advance / glyph.width if stretch or glyph.width > advance else 1
	offset = (advance - glyph.width * scale) / 2
	return TransformPen(pen, (scale, 0, 0, 1, offset, 0))


def fix_metrics(font):
	"""清除全部步进差分，保留CFF2的字重与字宽变化"""
	font["post"].isFixedPitch = 1
	os2 = font["OS/2"]
	os2.panose.bFamilyType = 2
	os2.panose.bProportion = 9
	os2.xAvgCharWidth = CELL
	for data in font["HVAR"].table.VarStore.VarData:
		for row in data.Item:
			row[:] = [0] * len(row)
