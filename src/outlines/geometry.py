"""创建基础轮廓并进行保留点序的几何运算"""

import math

import fontforge  # ty: ignore[import-not-found]  # 由FontForge的Python运行时提供


def rectangle(left, bottom, right, top):
	"""创建顺时针矩形轮廓"""
	contour = fontforge.contour(False)
	for x, y in ((left, bottom), (left, top), (right, top), (right, bottom)):
		contour += fontforge.point(x, y, True)
	contour.closed = True
	return contour


def circle(center_x, center_y, radius, clockwise=True):
	"""用四段三次贝塞尔曲线画圆，保持各母版的节点顺序"""
	contour = fontforge.contour(False)
	direction = -1 if clockwise else 1
	handle = radius * 4 / 3 * math.tan(math.pi / 8)
	for index in range(4):
		angle = -math.pi / 2 + direction * index * math.pi / 2
		x, y = math.cos(angle), math.sin(angle)
		for dx, dy, on_curve in (
			(radius * x, radius * y, True),
			(
				radius * x - direction * handle * y,
				radius * y + direction * handle * x,
				False,
			),
			(
				handle * x - direction * radius * y,
				handle * y + direction * radius * x,
				False,
			),
		):
			contour += fontforge.point(center_x + dx, center_y + dy, on_curve)
	contour.closed = True
	return contour


def embolden_contour(contour, amount):
	"""沿外法线加粗并保留点序、水平中心和垂直范围"""
	left, bottom, right, top = contour.boundingBox()
	points = [(point.x, point.y) for point in contour]
	direction = 1 if contour.isClockwise() else -1
	radius = amount / 2
	for index, point in enumerate(contour):
		x, y = points[index]
		previous = next(
			points[(index - step) % len(points)]
			for step in range(1, len(points))
			if points[(index - step) % len(points)] != (x, y)
		)
		following = next(
			points[(index + step) % len(points)]
			for step in range(1, len(points))
			if points[(index + step) % len(points)] != (x, y)
		)
		normals = []
		for dx, dy in (
			(x - previous[0], y - previous[1]),
			(following[0] - x, following[1] - y),
		):
			length = math.hypot(dx, dy)
			normals.append((-direction * dy / length, direction * dx / length))
		normal_x, normal_y = (
			normals[0][0] + normals[1][0],
			normals[0][1] + normals[1][1],
		)
		length = math.hypot(normal_x, normal_y)
		if length < 1e-6:
			normal_x, normal_y = normals[0]
			length = 1
		# 限制尖角延伸以免细小衬线形成长刺
		scale = min(
			radius
			/ max(
				1e-6, 1 + normals[0][0] * normals[1][0] + normals[0][1] * normals[1][1]
			),
			2 * radius / length,
		)
		point.x, point.y = x + normal_x * scale, y + normal_y * scale
	new_left, new_bottom, new_right, new_top = contour.boundingBox()
	scale_y = (top - bottom) / (new_top - new_bottom)
	contour.transform(
		(
			1,
			0,
			0,
			scale_y,
			(left + right - new_left - new_right) / 2,
			bottom - new_bottom * scale_y,
		)
	)
	return contour
