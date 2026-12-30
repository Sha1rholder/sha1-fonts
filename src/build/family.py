"""合成一个家族样式的变量字体与发布记录"""

from typing import Any, cast

from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont

from lib import (
	DIST,
	EPOCH,
	ROOT,
	BuildJob,
	FamilyConfig,
	font_path,
	patch_codepoints,
	style_name,
	variable_path,
)

from . import masters as master_builder
from . import variations
from .stat import build_stat_table


def build_family(config: FamilyConfig, jobs: list[BuildJob], italic: bool = False):
	"""分别合成直立或斜体网格并保留同家族样式关联"""
	original = TTFont(variable_path(config["source"], italic), recalcTimestamp=False)
	masters = {}
	instances = []
	for job in jobs:
		location = job["weight"], job["width"]
		masters[location] = master_builder.master_font(job, config, original)
		style = style_name(*location, italic)
		instances.append(
			{
				"location": {"wght": location[0], "wdth": location[1]},
				"stylename": style,
				"postscriptfontname": (config["patch"] + "-" + style).replace(" ", ""),
			}
		)
	font = masters[(400, 100)]
	FontBuilder(font=font).setupFvar(
		[
			("wght", config["minimum"], 400, 900, "Weight"),
			("wdth", 62.5, 100, 100, "Width"),
		],
		instances,
	)
	variations.exact_grid_variations(font, masters, config)
	font.recalcTimestamp = False
	head = cast(Any, font["head"])
	head.created = head.modified = EPOCH
	font["name"].setName(
		config["patch"].replace(" ", "") + ("Italic" if italic else ""), 25, 3, 1, 0x409
	)
	build_stat_table(font, config, italic)
	path = font_path(config, italic)
	font.save(path)
	font.close()
	original.close()
	print(f"Built {path.relative_to(ROOT)} ({len(jobs)} instances)", flush=True)
	return {
		"file": str(path.relative_to(DIST)),
		"family": config["patch"],
		"style": "italic" if italic else "normal",
		"instances": len(jobs),
		"weight_range": [config["minimum"], 900],
		"width_range": [62.5, 100],
		"codepoints": [
			f"U+{cp:04X}" for cp in sorted(patch_codepoints(config, italic))
		],
	}
