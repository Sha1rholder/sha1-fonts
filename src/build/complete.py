"""将拉丁、SC和补丁的CFF2轮廓与HVAR步进合并到同一轴空间"""

from typing import Any, cast

from fontTools.misc.psCharStrings import T2CharString
from fontTools.misc.roundTools import otRound
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont
from fontTools.varLib.builder import buildVarData, buildVarIdxMap, buildVarRegionList
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.varLib.models import piecewiseLinearMap

from lib import (
	DIST,
	EPOCH,
	FamilyConfig,
	complete_font_path,
	copyright_text,
	font_path,
	variable_path,
)

from .stat import build_stat_table


def build_complete(config: FamilyConfig, italic: bool = False):
	path = complete_font_path(config, italic)
	path.parent.mkdir(parents=True, exist_ok=True)
	with (
		TTFont(variable_path(config["source"], italic), recalcTimestamp=False) as font,
		TTFont(font_path(config, italic), recalcTimestamp=False) as patch,
	):
		axis = next(a for a in font["fvar"].axes if a.axisTag == "wght")
		if axis.minValue != config["minimum"]:
			instantiateVariableFont(
				font, {"wght": (config["minimum"], 400, 900)}, inplace=True
			)
		merger = Merger(font)
		if not italic:
			with TTFont(variable_path(config["cjk"])) as cjk:
				merger.add_cjk(cjk, set(patch.getBestCmap() or {}))
		merger.overlay(patch)
		merger.finish()
		_finalize(font, config, italic)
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

	def overlay(self, patch):
		"""补丁的网格支撑点必须随拉丁底字的avar一起映射"""
		top = patch["CFF2"].cff.topDictIndex[0]
		store = top.VarStore.otVarStore
		segments = self.font["avar"].segments
		supports = [
			{
				tag: tuple(piecewiseLinearMap(x, segments[tag]) for x in triple)
				for tag, triple in r.get_support(patch["fvar"].axes).items()
			}
			for r in store.VarRegionList.Region
		]
		vs = append_regions(self.top.VarStore.otVarStore, supports)
		(data,) = patch["HVAR"].table.VarStore.VarData
		outer = append_regions(self.hvar.VarStore, supports, data.Item)
		for cp, name in patch.getBestCmap().items():
			cs = top.CharStrings[name]
			cs.decompile()
			self.put(
				cp,
				name,
				[vs, "vsindex", *cs.program],
				patch["hmtx"][name],
				(outer << 16) | patch.getGlyphID(name),
			)

	def add_cjk(self, source, patched):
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
			if cp in self.cmap or cp in patched:
				continue
			glyphs = [gs[name] for gs in sets]
			regular, light, black = [otRound(g.width) for g in glyphs]
			deltas = (light - regular, black - regular)
			index = widths.setdefault(deltas, len(widths))
			program, bearing = cjk_program(glyphs, vs, self.top.FDArray[0].Private)
			self.put(cp, name, program, (regular, bearing), (outer << 16) | index)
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


def cjk_program(glyphs, vs, private):
	"""先对绝对坐标取整再计算Type 2相对差分，避免复杂汉字累积误差"""
	programs = []
	for glyph in glyphs:
		pen = T2CharStringPen(None, None, CFF2=True)
		glyph.draw(pen)
		programs.append(pen.getCharString(optimize=False).program)
	result = [vs, "vsindex"]
	defaults, deltas = [], []
	for regular, light, black in zip(*programs, strict=True):
		if isinstance(regular, str):
			if regular != light or regular != black:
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
			deltas.extend([light - regular, black - regular])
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
