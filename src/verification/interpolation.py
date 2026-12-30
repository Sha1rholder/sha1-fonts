"""核验命名母版的一致性与网格中间位置的双线性插值"""

from itertools import pairwise

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont

from build import masters as master_builder
from lib import WEIGHTS, WIDTHS, BuildJob, FamilyConfig, subset_font, variable_path

from . import custom, latin
from .geometry import best_cmap, bounds, outline, require


def sample(font, location, *, rounded=False, codepoints=None):
	"""直接采样浮点轮廓，避免静态实例把中间控制点先取整"""
	glyphs = font.getGlyphSet(location=location)
	builder = FontBuilder(font["head"].unitsPerEm, isTTF=False)
	# 完整字体与供体的字形名不同，按码位统一到静态母版的命名
	cmap = best_cmap(font)
	selected = {
		cp: f"uni{cp:04X}" for cp in (codepoints if codepoints is not None else cmap)
	}
	builder.setupGlyphOrder([".notdef", *selected.values()])
	builder.setupCharacterMap(selected)
	strings = {".notdef": T2CharStringPen(None, None, CFF2=True).getCharString()}
	metrics = {".notdef": (0, 0)}
	for cp, name in selected.items():
		glyph = glyphs[cmap[cp]]
		pen = T2CharStringPen(
			None, glyphs, roundTolerance=0.5 if rounded else 0, CFF2=True
		)
		glyph.draw(pen)
		strings[name] = pen.getCharString(optimize=False)
		metrics[name] = (glyph.width, glyph.lsb)
	builder.setupCFF2(strings)
	builder.setupHorizontalMetrics(metrics)
	result = builder.font
	for tag in ("post", "hhea"):
		result[tag] = font[tag]
	return result


def check_intermediate(
	font,
	config: FamilyConfig,
	jobs: list[BuildJob],
	original,
	masters: dict[tuple[int, float], TTFont] | None = None,
) -> int:
	"""核对每个网格中心等于四个角母版的双线性平均"""
	weights = [weight for weight in WEIGHTS if weight >= config["minimum"]]
	widths = list(WIDTHS)
	owned_masters = masters is None
	if masters is None:
		masters = {
			(job["weight"], job["width"]): master_builder.master_font(
				job, config, original
			)
			for job in jobs
		}
	source = subset_font(
		variable_path(config["source"], jobs[0]["italic"]),
		(0x31, 0x3E, 0x4F, 0x7C, 0x2014, 0x2026),
	)
	em_dash = (
		subset_font(variable_path("Noto_Sans"), (0x2014,))
		if jobs[0]["family"] == "mono"
		else source
	)
	cjk = subset_font(variable_path(config["cjk"]), (0x4E2D,))
	count = 0
	for low, high in pairwise(weights):
		for narrow, wide in pairwise(widths):
			instance = sample(
				font,
				{"wght": (low + high) / 2, "wdth": (narrow + wide) / 2},
				codepoints=jobs[0]["codepoints"],
			)
			corners = [
				masters[(weight, width)]
				for weight in (low, high)
				for width in (narrow, wide)
			]
			for cp, name in best_cmap(instance).items():
				box = bounds(instance, cp)
				width = instance["hmtx"][name][0]
				require(
					box[0] < box[2] and box[1] < box[3] and width > 0,
					f"Invalid intermediate: {config['complete']} {cp:04X}",
				)
				location = {"wght": (low + high) / 2, "wdth": (narrow + wide) / 2}
				actual = outline(instance, name)
				references = [outline(corner, name) for corner in corners]
				for index, point in enumerate(actual.coordinates):
					for dimension in (0, 1):
						average = (
							sum(
								corner.coordinates[index][dimension]
								for corner in references
							)
							/ 4
						)
						require(
							abs(point[dimension] - average) <= 0.1,
							f"Nonlinear interpolation: {config['complete']} {cp:04X} {location} {index} {point} {average}",
						)
				require(
					abs(width - sum(corner["hmtx"][name][0] for corner in corners) / 4)
					<= 1,
					f"Intermediate advance: {config['complete']} {cp:04X}",
				)
			with sample(
				source,
				{"wght": (low + high) / 2, "wdth": (narrow + wide) / 2},
			) as base:
				position = f"{config['complete']} {'Italic' if jobs[0]['italic'] else 'Roman'} {(low + high) / 2} {(narrow + wide) / 2}"
				custom.check_o(instance, base, position)
				latin.check_bar(instance, base, position)
				if 0x31 in best_cmap(instance):
					latin.check_one(instance, base, jobs[0]["family"], position)
				with sample(
					em_dash,
					{"wght": (low + high) / 2, "wdth": (narrow + wide) / 2},
				) as dash_base:
					latin.check_em_dash(instance, dash_base, position)
				latin.check_asterisk_alignment(instance, position)
				latin.check_ellipsis(instance, base, cjk, position)
			instance.close()
			count += 1
	if owned_masters:
		for master in masters.values():
			master.close()
	if em_dash is not source:
		em_dash.close()
	source.close()
	cjk.close()
	return count


def check_named_instance(instance, expected, original, position):
	"""核对命名实例与母版的点序坐标、步进和裁剪边界"""
	for name in instance.getGlyphOrder():
		actual = outline(instance, name)
		reference = outline(expected, name)
		require(
			actual.numberOfContours == reference.numberOfContours,
			f"Contour count: {position} {name}",
		)
		if actual.numberOfContours:
			require(
				len(actual.coordinates) == len(reference.coordinates),
				f"Point count: {position} {name}",
			)
			require(
				max(
					abs(a - b)
					for pair_a, pair_b in zip(actual.coordinates, reference.coordinates)
					for a, b in zip(pair_a, pair_b)
				)
				<= 0.1,
				f"Interpolation mismatch: {position} {name}",
			)
			require(
				actual.yMin >= -original["OS/2"].usWinDescent
				and actual.yMax <= original["OS/2"].usWinAscent,
				f"Font clipping bounds: {position} {name}",
			)
		require(
			abs(instance["hmtx"][name][0] - expected["hmtx"][name][0]) <= 1,
			f"Advance mismatch: {position} {name}",
		)
