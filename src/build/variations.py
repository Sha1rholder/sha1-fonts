"""为字重和字宽网格构造精确的轮廓与步进变化"""

from fontTools.fontBuilder import FontBuilder
from fontTools.misc.psCharStrings import T2CharString
from fontTools.ttLib import newTable
from fontTools.ttLib.tables import otTables
from fontTools.varLib.builder import buildVarData, buildVarRegionList, buildVarStore
from fontTools.varLib.models import normalizeValue

from lib import WIDTHS, family_weights


def local_support(values, value, limits):
	"""用相邻网格节点定义局部三角支撑"""
	index = values.index(value)
	neighbors = (
		values[max(0, index - 1)],
		value,
		values[min(len(values) - 1, index + 1)],
	)
	return tuple(normalizeValue(item, limits) for item in neighbors)


def exact_grid_variations(font, grid, config):
	"""用整数网格差分避免多层增量舍入影响同字重来源"""
	weights = family_weights(config)
	widths = list(WIDTHS)
	terms = []
	for weight, width in grid:
		if (weight, width) == (400, 100):
			continue
		support = {}
		if weight != 400:
			support["wght"] = local_support(
				weights, weight, (config["minimum"], 400, 900)
			)
		if width != 100:
			support["wdth"] = local_support(widths, width, (62.5, 100, 100))
		coefficients = [((weight, width), 1), ((400, 100), -1)]
		if weight != 400 and width != 100:
			coefficients = [
				((weight, width), 1),
				((weight, 100), -1),
				((400, width), -1),
				((400, 100), 1),
			]
		terms.append((support, coefficients))

	def deltas(values):
		return [
			sum(
				values[location] * coefficient for location, coefficient in coefficients
			)
			for _, coefficients in terms
		]

	strings, advance_deltas = {}, []
	for name in font.getGlyphOrder():
		programs = {
			loc: master["CFF2"].cff.topDictIndex[0].CharStrings[name].program
			for loc, master in grid.items()
		}
		program = []
		for operands in zip(*programs.values(), strict=True):
			values = dict(zip(grid, operands))
			default = values[(400, 100)]
			program.append(default)
			if any(isinstance(v, str) for v in operands):
				if len(set(operands)) != 1:
					raise ValueError(f"Incompatible master topology: {name}")
			elif len(set(operands)) > 1:
				program.extend(deltas(values))
				program.extend([1, "blend"])
		strings[name] = T2CharString(program=program)
		advance_deltas.append(
			deltas({loc: m["hmtx"][name][0] for loc, m in grid.items()})
		)

	supports = [support for support, _ in terms]
	FontBuilder(font=font).setupCFF2(strings, regions=supports)
	regions = buildVarRegionList(supports, ["wght", "wdth"])
	font["HVAR"] = newTable("HVAR")
	hvar = font["HVAR"].table = otTables.HVAR()  # ty: ignore[missing-attribute]  # fontTools运行时生成的表类型
	hvar.Version = 0x00010000
	hvar.VarStore = buildVarStore(
		regions, [buildVarData(range(len(terms)), advance_deltas, optimize=False)]
	)
	hvar.AdvWidthMap = hvar.LsbMap = hvar.RsbMap = None
