"""用发布字体和原始供体回归README要求及已修复的来源错误"""

import unittest
from copy import deepcopy

from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.varLib.instancer import instantiateVariableFont

from lib import FAMILIES, font_path, italic_styles, subset_font, variable_path
from verification.custom import check_o
from verification.geometry import best_cmap, bounds, contour_glyph
from verification.latin import (
	check_bar,
	check_ellipsis,
	check_em_dash,
	check_middle_alignment,
	check_one,
	check_zero,
)


def regular_instance(path):
	"""只提取字形回归所需字符并实例化常规字重"""
	with subset_font(
		path, (0x2A, 0x2D, 0x2E, 0x30, 0x31, 0x3E, 0x4F, 0x6C, 0x7C, 0x2014, 0x2026)
	) as font:
		return instantiateVariableFont(font, {"wght": 400, "wdth": 100}, inplace=False)


def replace_glyph(target, source, codepoint):
	"""替换单个轮廓以重现旧实现中的供体或笔画错误"""
	target_name = best_cmap(target)[codepoint]
	source_name = best_cmap(source)[codepoint]
	target["glyf"][target_name] = deepcopy(source["glyf"][source_name])
	target["hmtx"][target_name] = source["hmtx"][source_name]


class ReadmeContractTests(unittest.TestCase):
	"""覆盖艺术字O、点零、Mono底横和破折号的几何约束"""

	def test_asterisk_rejects_original_height(self):
		"""拒绝星号回到原生高位"""
		config = FAMILIES["sans"]
		with (
			regular_instance(font_path(config, False)) as patch,
			regular_instance(variable_path(config["source"])) as base,
		):
			replace_glyph(patch, base, 0x2A)
			with self.assertRaisesRegex(AssertionError, "Asterisk alignment"):
				check_middle_alignment(patch, base, "original asterisk")

	def test_ellipses_use_cjk_width_all_styles(self):
		"""五个样式的省略号使用汉字步进且保留垂直对齐与圆点形状"""
		for key, config in FAMILIES.items():
			for italic in italic_styles(key):
				with (
					self.subTest(family=key, italic=italic),
					regular_instance(font_path(config, italic)) as patch,
					regular_instance(variable_path(config["source"], italic)) as base,
					subset_font(variable_path(config["cjk"]), (0x4E2D,)) as cjk,
				):
					check_middle_alignment(patch, base, "regular")
					check_ellipsis(patch, base, cjk, "regular")

	def test_ellipsis_rejects_original_advance(self):
		"""拒绝省略号沿用拉丁步进或随字宽轴缩小"""
		for key, config in FAMILIES.items():
			with (
				self.subTest(family=key),
				regular_instance(font_path(config)) as patch,
				regular_instance(variable_path(config["source"])) as base,
				subset_font(variable_path(config["cjk"]), (0x4E2D,)) as cjk,
			):
				name = best_cmap(patch)[0x2026]
				patch["hmtx"][name] = (
					base["hmtx"][best_cmap(base)[0x2026]][0],
					patch["hmtx"][name][1],
				)
				with self.assertRaisesRegex(AssertionError, "Ellipsis CJK advance"):
					check_ellipsis(patch, base, cjk, "original advance")

	def test_ellipsis_rejects_changed_dots(self):
		"""拒绝水平拉伸圆点或破坏三个圆点的布局"""
		for change in ("stretch", "shift"):
			with (
				self.subTest(change=change),
				regular_instance(font_path(FAMILIES["mono"])) as patch,
				regular_instance(variable_path("Noto_Sans_Mono")) as base,
				subset_font(variable_path("Noto_Sans_SC"), (0x4E2D,)) as cjk,
			):
				glyph = patch["glyf"][best_cmap(patch)[0x2026]]
				for index in range(glyph.endPtsOfContours[0] + 1):
					x, y = glyph.coordinates[index]
					glyph.coordinates[index] = (
						x * 1.2 if change == "stretch" else x + 20,
						y,
					)
				with self.assertRaises(AssertionError):
					check_ellipsis(patch, base, cjk, change)

	def test_artistic_o_all_styles(self):
		"""五个发布样式均应具有原生圆环、开口及连续斜笔"""
		for key, config in FAMILIES.items():
			for italic in italic_styles(key):
				with (
					self.subTest(family=key, italic=italic),
					regular_instance(font_path(config, italic)) as patch,
					regular_instance(variable_path(config["source"], italic)) as base,
				):
					check_o(patch, base, "regular")

	def test_o_rejects_dotted_placeholder(self):
		"""拒绝来源O加居中句点的旧占位字形"""
		with (
			regular_instance(font_path(FAMILIES["sans"])) as patch,
			regular_instance(variable_path("Noto_Sans")) as base,
		):
			glyphs = base.getGlyphSet()
			cmap = best_cmap(base)
			pen = TTGlyphPen(glyphs)
			glyphs[cmap[0x4F]].draw(pen)
			outer, period = bounds(base, 0x4F), bounds(base, 0x2E)
			glyphs[cmap[0x2E]].draw(
				TransformPen(
					pen,
					(
						1,
						0,
						0,
						1,
						(outer[0] + outer[2] - period[0] - period[2]) / 2,
						(outer[1] + outer[3] - period[1] - period[3]) / 2,
					),
				)
			)
			patch["glyf"][best_cmap(patch)[0x4F]] = pen.glyph()
			with self.assertRaisesRegex(AssertionError, "O contour count"):
				check_o(patch, base, "dotted placeholder")

	def test_o_rejects_plain_bowl(self):
		"""拒绝没有斜笔与开口的原生O"""
		with (
			regular_instance(font_path(FAMILIES["serif"])) as patch,
			regular_instance(variable_path("Noto_Serif")) as base,
		):
			replace_glyph(patch, base, 0x4F)
			with self.assertRaisesRegex(AssertionError, "O diagonal terminals"):
				check_o(patch, base, "plain bowl")

	def test_o_retains_mono_advance(self):
		"""拒绝艺术字修改Mono等宽步进"""
		with (
			regular_instance(font_path(FAMILIES["mono"])) as patch,
			regular_instance(variable_path("Noto_Sans_Mono")) as base,
		):
			name = best_cmap(patch)[0x4F]
			advance, bearing = patch["hmtx"][name]
			patch["hmtx"][name] = (advance + 20, bearing)
			with self.assertRaisesRegex(AssertionError, "O advance"):
				check_o(patch, base, "wrong mono advance")

	def test_o_rejects_upright_italic(self):
		"""拒绝在Italic字体中沿用直立艺术字"""
		with (
			regular_instance(font_path(FAMILIES["serif"], True)) as patch,
			regular_instance(variable_path("Noto_Serif", True)) as base,
			regular_instance(font_path(FAMILIES["serif"])) as wrong,
		):
			replace_glyph(patch, wrong, 0x4F)
			with self.assertRaises(AssertionError):
				check_o(patch, base, "upright italic")

	def test_native_dotted_zeros(self):
		"""每个已发布样式的点零都必须保留本家族原生来源"""
		for key, config in FAMILIES.items():
			for italic in italic_styles(key):
				with (
					self.subTest(family=key, italic=italic),
					regular_instance(font_path(config, italic)) as patch,
					regular_instance(variable_path(config["source"], italic)) as base,
				):
					check_zero(patch, base, key, "regular")

	def test_zero_rejects_wrong_family(self):
		"""拒绝将Mono零借给Sans的旧实现"""
		with (
			regular_instance(font_path(FAMILIES["sans"])) as patch,
			regular_instance(variable_path("Noto_Sans")) as base,
			regular_instance(font_path(FAMILIES["mono"])) as wrong,
		):
			replace_glyph(patch, wrong, 0x30)
			with self.assertRaises(AssertionError):
				check_zero(patch, base, "sans", "wrong donor")

	def test_zero_rejects_slash(self):
		"""拒绝Mono保留原始斜线零的旧实现"""
		with (
			regular_instance(font_path(FAMILIES["mono"])) as patch,
			regular_instance(variable_path("Noto_Sans_Mono")) as base,
		):
			replace_glyph(patch, base, 0x30)
			with self.assertRaises(AssertionError):
				check_zero(patch, base, "mono", "slashed zero")

	def test_zero_rejects_missing_dot(self):
		"""拒绝只有内外轮廓而没有实心点的零"""
		with (
			regular_instance(font_path(FAMILIES["serif"])) as patch,
			regular_instance(variable_path("Noto_Serif")) as base,
		):
			replace_glyph(patch, base, 0x30)
			with self.assertRaisesRegex(AssertionError, "Zero dot count"):
				check_zero(patch, base, "serif", "missing dot")

	def test_ones_have_flag_and_foot(self):
		"""核验五个样式的实心尖顶和家族底横并拒绝原始数字1"""
		for key, config in FAMILIES.items():
			for italic in italic_styles(key):
				with (
					self.subTest(family=key, italic=italic),
					regular_instance(font_path(config, italic)) as patch,
					regular_instance(variable_path(config["source"], italic)) as base,
				):
					check_one(patch, base, key, "regular")
					replace_glyph(patch, base, 0x31)
					with self.assertRaises(AssertionError):
						check_one(patch, base, key, "original one")

	def test_one_rejects_flat_top(self):
		"""拒绝旗头与竖干顶部之间重新出现水平台阶"""
		with (
			regular_instance(font_path(FAMILIES["mono"])) as patch,
			regular_instance(variable_path("Noto_Sans_Mono")) as base,
		):
			glyph = patch["glyf"][best_cmap(patch)[0x31]]
			peak = max(
				range(len(glyph.coordinates)), key=lambda i: glyph.coordinates[i][1]
			)
			points = list(glyph.coordinates)
			x, y = points[peak]
			glyph.coordinates = GlyphCoordinates(
				[*points[:peak], (x - 20, y), *points[peak:]]
			)
			glyph.flags.insert(peak, 1)
			glyph.endPtsOfContours = [end + 1 for end in glyph.endPtsOfContours]
			with self.assertRaisesRegex(AssertionError, "One single apex"):
				check_one(patch, base, "mono", "flat top")

	def test_sans_one_rejects_original_advance(self):
		"""拒绝Sans数字1保留原来的过宽步进"""
		with (
			regular_instance(font_path(FAMILIES["sans"])) as patch,
			regular_instance(variable_path("Noto_Sans")) as base,
		):
			name = best_cmap(patch)[0x31]
			patch["hmtx"][name] = (
				base["hmtx"][best_cmap(base)[0x31]][0],
				patch["hmtx"][name][1],
			)
			with self.assertRaisesRegex(AssertionError, "One advance"):
				check_one(patch, base, "sans", "original advance")

	def test_serif_one_retains_native_foot(self):
		"""拒绝破坏Serif数字1原生底部衬线的修改"""
		with (
			regular_instance(font_path(FAMILIES["serif"])) as patch,
			regular_instance(variable_path("Noto_Serif")) as base,
		):
			glyph = patch["glyf"][best_cmap(patch)[0x31]]
			for index, (x, y) in enumerate(glyph.coordinates):
				if y < 100:
					glyph.coordinates[index] = (x + 20, y)
			with self.assertRaisesRegex(AssertionError, "Source outline was changed"):
				check_one(patch, base, "serif", "changed foot")

	def test_one_rejects_missing_foot(self):
		"""拒绝删除底横后退回旧设计的数字1"""
		with (
			regular_instance(font_path(FAMILIES["mono"])) as patch,
			regular_instance(variable_path("Noto_Sans_Mono")) as base,
		):
			glyph = patch["glyf"][best_cmap(patch)[0x31]]
			glyph.numberOfContours -= 1
			glyph.endPtsOfContours.pop()
			glyph.coordinates = glyph.coordinates[: glyph.endPtsOfContours[-1] + 1]
			glyph.flags = glyph.flags[: glyph.endPtsOfContours[-1] + 1]
			with self.assertRaisesRegex(AssertionError, "One flag/foot contour count"):
				check_one(patch, base, "mono", "missing foot")

	def test_bars_use_full_height(self):
		"""核验五个样式占满升降部并拒绝原来的百分之十加长"""
		for key, config in FAMILIES.items():
			for italic in italic_styles(key):
				with (
					self.subTest(family=key, italic=italic),
					regular_instance(font_path(config, italic)) as patch,
					regular_instance(variable_path(config["source"], italic)) as base,
				):
					check_bar(patch, base, "regular")
					glyph = patch["glyf"][best_cmap(patch)[0x7C]]
					_, low, _, high = bounds(base, 0x7C)
					old_low, old_high = (
						low - (high - low) * 0.05,
						high + (high - low) * 0.05,
					)
					for index in range(glyph.endPtsOfContours[0] + 1):
						x, y = glyph.coordinates[index]
						glyph.coordinates[index] = (x, old_low if y < 0 else old_high)
					with self.assertRaisesRegex(AssertionError, "Bar full height"):
						check_bar(patch, base, "old length")

	def test_mono_em_dash_uses_sans(self):
		"""确认Mono使用Sans破折号的原始步进并拒绝等宽来源"""
		with (
			regular_instance(font_path(FAMILIES["mono"])) as patch,
			regular_instance(variable_path("Noto_Sans")) as source,
			regular_instance(variable_path("Noto_Sans_Mono")) as wrong,
		):
			check_em_dash(patch, source, "regular")
			name = best_cmap(patch)[0x2014]
			metrics = patch["hmtx"][name]
			patch["hmtx"][name] = (
				wrong["hmtx"][best_cmap(wrong)[0x2014]][0],
				metrics[1],
			)
			with self.assertRaisesRegex(AssertionError, "Em dash advance"):
				check_em_dash(patch, source, "wrong em dash advance")
			patch["hmtx"][name] = metrics
			dot = contour_glyph(patch["glyf"][name], 1)
			pen = TTGlyphPen(None)
			wrong["glyf"][best_cmap(wrong)[0x2014]].draw(pen, wrong["glyf"])
			dot.draw(pen, patch["glyf"])
			patch["glyf"][name] = pen.glyph()
			with self.assertRaises(AssertionError):
				check_em_dash(patch, source, "wrong em dash")

	def test_em_dashes_have_center_dots(self):
		"""核验五个样式的破折号并拒绝没有圆点的原生轮廓"""
		for key, config in FAMILIES.items():
			for italic in italic_styles(key):
				with (
					self.subTest(family=key, italic=italic),
					regular_instance(font_path(config, italic)) as patch,
					regular_instance(
						variable_path(
							"Noto_Sans" if key == "mono" else config["source"], italic
						)
					) as base,
				):
					check_em_dash(patch, base, "regular")
					replace_glyph(patch, base, 0x2014)
					with self.assertRaisesRegex(
						AssertionError, "Em dash contour count"
					):
						check_em_dash(patch, base, "missing dot")

	def test_em_dash_rejects_shifted_dot(self):
		"""拒绝圆点偏离横线中心"""
		with (
			regular_instance(font_path(FAMILIES["sans"])) as patch,
			regular_instance(variable_path("Noto_Sans")) as base,
		):
			glyph = patch["glyf"][best_cmap(patch)[0x2014]]
			for index in range(glyph.endPtsOfContours[-2] + 1, len(glyph.coordinates)):
				x, y = glyph.coordinates[index]
				glyph.coordinates[index] = (x + 20, y)
			with self.assertRaisesRegex(AssertionError, "Em dash dot center"):
				check_em_dash(patch, base, "shifted dot")

	def test_mono_has_no_italic_release(self):
		"""确认Mono没有斜体发布配置且保留点零与破折号覆盖"""
		self.assertEqual(italic_styles("mono"), (False,))
		self.assertEqual(FAMILIES["mono"]["italic_codepoints"], ())
		with TTFont(font_path(FAMILIES["mono"])) as font:
			self.assertTrue({0x30, 0x31, 0x2014} <= set(best_cmap(font)))
