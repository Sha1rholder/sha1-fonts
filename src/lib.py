"""定义字体配置、项目路径和来源字体处理"""

import hashlib
from collections.abc import Iterator
from pathlib import Path
from typing import NotRequired, TypedDict

EPOCH = 3856896000
OUTLINE_DESIGN_VERSION = 20
WEIGHTS = {
	100: "Thin",
	200: "ExtraLight",
	300: "Light",
	400: "Regular",
	500: "Medium",
	600: "SemiBold",
	700: "Bold",
	800: "ExtraBold",
	900: "Black",
}
WIDTHS = {62.5: "ExtraCondensed", 75: "Condensed", 87.5: "SemiCondensed", 100: ""}
BACKTICK_SIDE = 200  # 反引号倒正三角边长
PUNCTUATION_TOP_REFERENCE = 0x4E2D  # 以同字重“中”的上界作为满高汉字顶线
PUNCTUATION_DOT_SHIFT = 16
PUNCTUATION_RIGHT_SHIFT = {"sans": 150, "serif": 150, "mono": 150, "terminal": 200}
SINGLE_QUOTES = (0x2018, 0x2019)
QUOTES = (*SINGLE_QUOTES, 0x201C, 0x201D)
PUNCTUATION = (0x3001, 0x3002, 0xFF01, 0xFF08, 0xFF09, 0xFF0C, 0xFF1A, 0xFF1B, 0xFF1F)


class FamilyConfig(TypedDict):
	"""声明家族的来源与重绘字符集合"""

	complete: str
	source: str
	cjk: str
	minimum: int
	codepoints: tuple[int, ...]
	italic_codepoints: tuple[int, ...]
	terminal: NotRequired[bool]


class OutlineDesign(TypedDict):
	"""决定缓存轮廓能否复用的设计参数"""

	codepoints: list[int]
	slanted_codepoints: list[int]
	punctuation_top_reference: int
	punctuation_dot_shift: float
	punctuation_right_shift: int
	outline_design_version: int
	source_fingerprint: str


class BuildJob(OutlineDesign):
	"""声明经JSON传递给FontForge及验证器的单个母版任务"""

	family: str
	italic: bool
	weight: int
	width: float
	base: str
	cjk: str
	quotes: NotRequired[str]
	em_dash: NotRequired[str]
	italic_angle: float
	caret_slope_rise: int
	caret_slope_run: int
	output: str


SANS_MODIFIED = (*map(ord, "*-01Ol`|—…"), *QUOTES)
SERIF_MODIFIED = (*map(ord, "*-01O`|—…"), *SINGLE_QUOTES)
FAMILIES: dict[str, FamilyConfig] = {
	"sans": {
		"complete": "Sha1 Sans",
		"source": "Noto_Sans",
		"cjk": "Noto_Sans_SC",
		"minimum": 100,
		"codepoints": (*SANS_MODIFIED, *PUNCTUATION),
		"italic_codepoints": SANS_MODIFIED,
	},
	"serif": {
		"complete": "Sha1 Serif",
		"source": "Noto_Serif",
		"cjk": "Noto_Serif_SC",
		"minimum": 200,
		"codepoints": (*SERIF_MODIFIED, *PUNCTUATION),
		"italic_codepoints": SERIF_MODIFIED,
	},
	"mono": {
		"complete": "Sha1 IDE",
		"source": "Noto_Sans_Mono",
		"cjk": "Noto_Sans_SC",
		"minimum": 100,
		"codepoints": (*SANS_MODIFIED, *PUNCTUATION),
		"italic_codepoints": (),
	},
}

FAMILIES["terminal"] = {
	**FAMILIES["mono"],
	"complete": "Sha1 Terminal",
	"terminal": True,
}


def italic_styles(key: str) -> tuple[bool, ...]:
	"""返回家族需要构建的直立和斜体样式"""
	return (False, True) if FAMILIES[key]["italic_codepoints"] else (False,)


def iter_styles(
	*, outlines_only: bool = False
) -> Iterator[tuple[str, FamilyConfig, bool]]:
	"""按发布顺序遍历家族及其样式"""
	for key, config in FAMILIES.items():
		# Terminal复用IDE的FontForge母版，在编译CFF2时适配固定字格
		if outlines_only and config.get("terminal"):
			continue
		for italic in italic_styles(key):
			yield key, config, italic


def style_jobs(jobs: list[BuildJob], key: str, italic: bool) -> list[BuildJob]:
	"""取出发布样式对应的FontForge母版"""
	source = "mono" if key == "terminal" else key
	return [job for job in jobs if job["family"] == source and job["italic"] == italic]


def family_weights(config: FamilyConfig) -> list[int]:
	"""仅使用该家族有SC供体的字重"""
	return [weight for weight in WEIGHTS if weight >= config["minimum"]]


def modified_codepoints(config: FamilyConfig, italic: bool = False) -> tuple[int, ...]:
	"""返回当前样式需要重绘的字符集"""
	return config["italic_codepoints"] if italic else config["codepoints"]


def slanted_codepoints(key: str, italic: bool) -> tuple[int, ...]:
	"""选择没有原生斜体来源而需在构建时倾斜的字符"""
	return (0x6C,) if italic and key == "sans" else ()


def style_name(weight: int, width: float, italic: bool = False) -> str:
	"""组合可安装的宽度、字重与斜体样式名称"""
	weight_name = "" if (italic or width != 100) and weight == 400 else WEIGHTS[weight]
	return " ".join(
		part
		for part in (WIDTHS[width], weight_name, "Italic" if italic else "")
		if part
	)


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "sha1-fonts"
TEMP_ROOT = DIST / "temp"
SOURCES = TEMP_ROOT / "noto"
TEMP = TEMP_ROOT / "build"
FONTFORGE_SCRIPT = ROOT / "src" / "main.py"


def variable_path(directory: str, italic: bool = False) -> Path:
	"""只读构建目录中的指定样式，缺少斜体时不能静默回退"""
	style = "-Italic" if italic else ""
	return SOURCES / f"{directory.replace('_', '')}{style}.otf"


def license_paths():
	for directory in sorted(
		{c[k] for c in FAMILIES.values() for k in ("source", "cjk")}
	):
		yield SOURCES / f"{directory}-OFL.txt"


def complete_font_path(config: FamilyConfig, italic: bool = False) -> Path:
	"""返回样式对应的完整字体发布文件路径"""
	style = "-Italic" if italic else ""
	return (
		DIST
		/ f"{config['complete'].replace(' ', '')}{style}-VariableFont_wdth,wght.otf"
	)


def source_hashes():
	"""只计入受锁文件管理的来源，忽略旧缓存和无关文件"""
	paths = {variable_path(c["source"], i) for _, c, i in iter_styles()}
	paths.update(variable_path(c["cjk"]) for c in FAMILIES.values())
	paths.update(license_paths())
	return {
		path.name: hashlib.sha256(path.read_bytes()).hexdigest()
		for path in sorted(paths)
	}


def subset_font(path, codepoints):
	"""仅提取重绘字形所需的来源轮廓"""
	from fontTools import subset
	from fontTools.ttLib import TTFont

	font = TTFont(path, recalcTimestamp=False)
	options = subset.Options(
		layout_features=[], name_IDs=["*"], name_legacy=True, name_languages=["*"]
	)
	worker = subset.Subsetter(options=options)
	worker.populate(unicodes=codepoints)
	worker.subset(font)
	return font


def instantiate(font, weight: int, width: float, path: Path) -> str:
	"""保存临时静态来源并返回任务文件使用的路径"""
	from fontTools.fontBuilder import FontBuilder
	from fontTools.pens.t2CharStringPen import T2CharStringPen
	from fontTools.varLib.instancer import instantiateVariableFont

	location = {"wght": weight, "wdth": width}
	with instantiateVariableFont(
		font, {a.axisTag: location[a.axisTag] for a in font["fvar"].axes}, inplace=False
	) as instance:
		# FontForge对CID字体按子字体编码，改用具名的静态CFF供体
		glyphs = instance.getGlyphSet()
		strings = {}
		for name in instance.getGlyphOrder():
			pen = T2CharStringPen(instance["hmtx"][name][0], glyphs)
			glyphs[name].draw(pen)
			strings[name] = pen.getCharString(optimize=False)
		del instance["CFF2"]
		FontBuilder(font=instance).setupCFF("NotoDonor", {}, strings, {})
		instance.save(path)
	return str(path)


def copyright_text():
	"""保留各来源版权声明并注明派生修改"""
	lines = []
	for path in license_paths():
		line = path.read_text(encoding="utf-8").splitlines()[0]
		if line not in lines:
			lines.append(line)
	lines.append(
		"Copyright 2026 Sha1 font contributors. Modifications to the original fonts."
	)
	return "\n".join(lines)


def write_license():
	"""为派生字体附上OFL"""
	license_text = (SOURCES / "Noto_Sans-OFL.txt").read_text(encoding="utf-8")
	license_text = copyright_text() + "\n\n" + license_text.split("\n\n", 1)[1]
	(DIST / "OFL.txt").write_text(license_text, encoding="utf-8")
