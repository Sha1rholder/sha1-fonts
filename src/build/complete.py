"""将拉丁、SC和重绘字形的CFF2轮廓与HVAR步进合并到同一轴空间"""

from typing import Any, cast

from fontTools.cffLib.specializer import specializeProgram
from fontTools.misc.psCharStrings import T2CharString
from fontTools.misc.roundTools import otRound
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont
from fontTools.varLib.builder import buildVarData, buildVarIdxMap, buildVarRegionList
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.varLib.models import VariationModel, piecewiseLinearMap

from lib import (
	DIST,
	EPOCH,
	BuildJob,
	FamilyConfig,
	complete_font_path,
	copyright_text,
	variable_path,
)

from . import family, terminal
from .stat import build_stat_table


def build_complete(config: FamilyConfig, jobs: list[BuildJob], italic: bool = False):
	path = complete_font_path(config, italic)
	path.parent.mkdir(parents=True, exist_ok=True)
	with TTFont(variable_path(config["source"], italic), recalcTimestamp=False) as font:
		axis = next(a for a in font["fvar"].axes if a.axisTag == "wght")
		if axis.minValue != config["minimum"]:
			instantiateVariableFont(
				font, {"wght": (config["minimum"], 400, 900)}, inplace=True
			)
		# Serif裁剪字重轴会改变加号的轻字重轮廓，须在裁剪后测量
		with family.build_grid(config, jobs, font) as grid:
			merger = Merger(font)
			if config.get("terminal"):
				merger.fit_latin()
			if not italic:
				with TTFont(variable_path(config["cjk"])) as cjk:
					merger.add_cjk(
						cjk,
						set(grid.getBestCmap() or {}),
						fixed=config.get("terminal", False),
					)
			merger.overlay(grid)
		merger.finish()
		_finalize(font, config, italic)
		if config.get("terminal"):
			terminal.fix_metrics(font)
		elif config["source"] == "Noto_Sans_Mono":
			# IDE保留多种步进，不继承供体的等宽分类
			cast(Any, font["post"]).isFixedPitch = 0
			cast(Any, font["OS/2"]).panose.bProportion = 0
		font.save(path)
		glyph_count = len(font.getGlyphOrder())
	print(f"Built {path.name} ({glyph_count} glyphs)", flush=True)
	return {
		"file": str(path.relative_to(DIST)),
		"family": config["complete"],
		"style": "italic" if italic else "normal",
		"glyphs": glyph_count,
	}


def append_regions(store, supports, items=None):
	"""追加一组局部差分，既不重排也不覆盖来源已有的区域索引"""
	regions = store.VarRegionList
	start = len(regions.Region)
	regions.Region.extend(buildVarRegionList(supports, ["wght", "wdth"]).Region)
	regions.RegionCount = len(regions.Region)
	store.VarData.append(
		buildVarData(range(start, regions.RegionCount), items, optimize=False)
	)
	store.VarDataCount = len(store.VarData)
	return store.VarDataCount - 1


class Merger:
	def __init__(self, font):
		self.font = font
		self.top = font["CFF2"].cff.topDictIndex[0]
		self.strings = self.top.CharStrings
		self.order = list(font.getGlyphOrder())
		self.cmap = dict(font.getBestCmap())
		self.hvar = font["HVAR"].table
		if len(self.top.FDArray) != 1 or hasattr(self.top, "FDSelect"):
			raise ValueError("Expected a single Latin CFF2 dictionary")
		self.advances = (
			dict(self.hvar.AdvWidthMap.mapping)
			if self.hvar.AdvWidthMap
			else {name: i for i, name in enumerate(self.order)}
		)
		self.cjk_codepage_ranges = (0, 0)

	def put(self, cp, name, program, metrics, var_index):
		target = self.cmap.get(cp)
		if target is None:
			target = name
			if target in self.strings:
				target = f"sha1.u{cp:04X}"
			self.strings.charStrings[target] = len(self.order)
			self.strings.charStringsIndex.append(None)
			self.order.append(target)
		string = T2CharString(
			program=program,
			private=self.top.FDArray[0].Private,
			globalSubrs=self.top.GlobalSubrs,
		)
		string.compile(isCFF2=True)
		self.strings[target] = string
		self.cmap[cp] = target
		self.font["hmtx"][target] = metrics
		self.advances[target] = var_index

	def overlay(self, grid):
		"""重绘字形的网格支撑点必须随拉丁底字的avar一起映射"""
		top = grid["CFF2"].cff.topDictIndex[0]
		store = top.VarStore.otVarStore
		segments = self.font["avar"].segments
		supports = [
			{
				tag: tuple(piecewiseLinearMap(x, segments[tag]) for x in triple)
				for tag, triple in r.get_support(grid["fvar"].axes).items()
			}
			for r in store.VarRegionList.Region
		]
		vs = append_regions(self.top.VarStore.otVarStore, supports)
		(data,) = grid["HVAR"].table.VarStore.VarData
		outer = append_regions(self.hvar.VarStore, supports, data.Item)
		for cp, name in grid.getBestCmap().items():
			cs = top.CharStrings[name]
			cs.decompile()
			self.put(
				cp,
				name,
				[vs, "vsindex", *cs.program],
				grid["hmtx"][name],
				# 反引号沿用拉丁供体的原始步进差分
				self.advances[self.cmap[cp]]
				if cp == 0x60
				else (outer << 16) | grid.getGlyphID(name),
			)
		# 连字符直接复用加号的HVAR步进，避免中间字重、字宽的取整误差
		self.advances[self.cmap[0x2D]] = self.advances[self.cmap[0x2B]]

	def fit_latin(self):
		"""在Noto Mono的每个CFF2支撑点居中，窄体仍使用相同的步进"""
		store = self.top.VarStore.otVarStore
		axes = self.font["fvar"].axes
		locations = [{}] + [
			{tag: peak for tag, (_, peak, _) in region.get_support(axes).items()}
			for region in store.VarRegionList.Region
		]
		model = VariationModel(locations, axisOrder=["wght", "wdth"])
		sets = [
			self.font.getGlyphSet(location=loc, normalized=True) for loc in locations
		]
		vs = append_regions(store, model.supports[1:])
		codepoints = {name: cp for cp, name in self.cmap.items()}
		private = self.top.FDArray[0].Private
		for name in self.order:
			cp = codepoints.get(name)
			glyphs = [gs[name] for gs in sets]
			advance = terminal.cell_width(cp, glyphs[0].width)
			if all(g.width == advance for g in glyphs):
				continue
			program, bearing = variable_program(
				glyphs,
				vs,
				private,
				get_num_regions=self.top.VarStore.getNumRegions,
				advance=advance,
				model=model,
				stretch=cp is not None and 0x2500 <= cp <= 0x259F,
			)
			self.strings[name] = T2CharString(
				program=program, private=private, globalSubrs=self.top.GlobalSubrs
			)
			self.font["hmtx"][name] = (advance, bearing)

	def add_cjk(self, source, modified, *, fixed=False):
		"""SC只有一个从最细到最粗的差分。以400为原点拆成轻、重两段"""
		(axis,) = source["fvar"].axes
		store = source["CFF2"].cff.topDictIndex[0].VarStore.otVarStore
		regions = [
			r.get_support(source["fvar"].axes) for r in store.VarRegionList.Region
		]
		if axis.defaultValue != axis.minValue or regions != [{"wght": (0, 1, 1)}]:
			raise ValueError("Expected two SC weight masters")
		supports = [{"wght": (-1, -1, 0)}, {"wght": (0, 1, 1)}]
		vs = append_regions(self.top.VarStore.otVarStore, supports)
		outer = len(self.hvar.VarStore.VarData)
		widths = {}
		sets = [
			source.getGlyphSet(location={"wght": w})
			for w in (400, axis.minValue, axis.maxValue)
		]
		for cp, name in source.getBestCmap().items():
			if cp in self.cmap or cp in modified:
				continue
			glyphs = [gs[name] for gs in sets]
			regular, light, black = [otRound(g.width) for g in glyphs]
			advance = terminal.cell_width(cp, regular) if fixed else None
			deltas = (0, 0) if fixed else (light - regular, black - regular)
			index = widths.setdefault(deltas, len(widths))
			program, bearing = variable_program(
				glyphs,
				vs,
				self.top.FDArray[0].Private,
				get_num_regions=self.top.VarStore.getNumRegions,
				advance=advance,
			)
			self.put(
				cp,
				name,
				program,
				(advance if fixed else regular, bearing),
				(outer << 16) | index,
			)
		cjk_os2 = cast(Any, source["OS/2"])
		self.cjk_codepage_ranges = (
			self.cjk_codepage_ranges[0] | cjk_os2.ulCodePageRange1,
			self.cjk_codepage_ranges[1] | cjk_os2.ulCodePageRange2,
		)
		append_regions(self.hvar.VarStore, supports, list(widths))

	def finish(self):
		self.font.setGlyphOrder(self.order)
		self.top.charset = self.order
		self.font["maxp"].numGlyphs = len(self.order)
		self.hvar.AdvWidthMap = buildVarIdxMap(
			[self.advances[n] for n in self.order], self.order
		)
		for table in self.font["cmap"].tables:
			if table.isUnicode() and table.format in (4, 12):
				table.cmap.update(
					{
						cp: name
						for cp, name in self.cmap.items()
						if table.format == 12 or cp <= 0xFFFF
					}
				)
		os2 = cast(Any, self.font["OS/2"])
		os2.recalcUnicodeRanges(self.font)
		os2.ulCodePageRange1 |= self.cjk_codepage_ranges[0]
		os2.ulCodePageRange2 |= self.cjk_codepage_ranges[1]


def variable_program(
	glyphs,
	vs,
	private,
	*,
	get_num_regions=None,
	advance=None,
	model=None,
	stretch=False,
):
	"""先对绝对坐标取整再计算Type 2相对差分，避免复杂汉字累积误差"""
	programs = []
	for glyph in glyphs:
		pen = T2CharStringPen(None, None, CFF2=True)
		glyph.draw(
			pen
			if advance is None
			else terminal.cell_pen(pen, glyph, advance, stretch=stretch)
		)
		programs.append(pen.getCharString(optimize=False).program)
	result = [vs, "vsindex"]
	defaults, deltas = [], []
	for values in zip(*programs, strict=True):
		regular = values[0]
		if isinstance(regular, str):
			if len(set(values)) != 1:
				raise ValueError(f"Incompatible CFF2 operators: {glyphs[0].name}")
			result.extend(defaults)
			if any(deltas):
				result.extend(deltas)
				result.extend([len(defaults), "blend"])
			result.append(regular)
			defaults.clear()
			deltas.clear()
		else:
			defaults.append(regular)
			if model is None:
				deltas.extend([values[1] - regular, values[2] - regular])
			else:
				deltas.extend(model.getDeltas(values, round=otRound)[1:])
	if get_num_regions is not None:
		result = specializeProgram(result, getNumRegions=get_num_regions)
	box = T2CharString(program=programs[0], private=private).calcBounds(None)
	return result, otRound(box[0]) if box else 0


def _finalize(font: TTFont, config: FamilyConfig, italic: bool) -> None:
	"""写入Sha1完整字体元数据"""
	font.recalcTimestamp = False
	head = cast(Any, font["head"])
	head.created = head.modified = EPOCH
	head.fontRevision = 0
	for name_id in (0, 1, 2, 3, 4, 5, 6, 16, 17, 25):
		font["name"].removeNames(name_id)
	family = config["complete"]
	style = "Italic" if italic else "Regular"
	postscript = family.replace(" ", "") + "-" + style
	for platform, encoding, language in ((3, 1, 0x409), (1, 0, 0)):
		for name_id, value in (
			(0, copyright_text()),
			(1, family),
			(2, style),
			(3, f"SHA1;{postscript}"),
			(4, f"{family} {style}"),
			(6, postscript),
			(16, family),
			(17, style),
			(25, family.replace(" ", "")),
		):
			font["name"].setName(value, name_id, platform, encoding, language)
	build_stat_table(font, config, italic)
