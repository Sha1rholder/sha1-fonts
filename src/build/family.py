"""将重绘字形合成为内存中的CFF2和HVAR插值网格"""

from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont

from lib import BuildJob, FamilyConfig

from . import masters, variations


def build_grid(config: FamilyConfig, jobs: list[BuildJob], original: TTFont) -> TTFont:
	grid = {
		(job["weight"], job["width"]): masters.master_font(job, config, original)
		for job in jobs
	}
	font = grid[(400, 100)]
	builder = FontBuilder(font=font)
	builder.setupNameTable({})
	builder.setupFvar(
		[
			("wght", config["minimum"], 400, 900, "Weight"),
			("wdth", 62.5, 100, 100, "Width"),
		],
		[],
	)
	variations.exact_grid_variations(font, grid, config)
	return font
