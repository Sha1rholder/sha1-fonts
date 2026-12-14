"""补丁和完整字体共用的样式属性表"""

from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont

from lib import WEIGHTS, WIDTHS, FamilyConfig, family_weights


def build_stat_table(font: TTFont, config: FamilyConfig, italic: bool) -> None:
	"""写入字重、字宽和斜体轴的名称及默认值"""
	buildStatTable(
		font,
		[
			{
				"tag": "wght",
				"name": "Weight",
				"values": [
					{
						"value": weight,
						"name": WEIGHTS[weight],
						"flags": 2 if weight == 400 else 0,
					}
					for weight in family_weights(config)
				],
			},
			{
				"tag": "wdth",
				"name": "Width",
				"values": [
					{
						"value": width,
						"name": name or "Normal",
						"flags": 2 if width == 100 else 0,
					}
					for width, name in WIDTHS.items()
				],
			},
			{
				"tag": "ital",
				"name": "Italic",
				"values": [
					{"value": 1, "name": "Italic"}
					if italic
					else {"value": 0, "name": "Roman", "flags": 2, "linkedValue": 1}
				],
			},
		],
	)
