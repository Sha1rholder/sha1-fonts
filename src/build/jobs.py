"""准备供体实例并检查轮廓缓存覆盖的设计网格"""

import hashlib
from contextlib import nullcontext
from functools import cache

import lib as sources
from lib import (
	FAMILIES,
	OUTLINE_DESIGN_VERSION,
	PUNCTUATION,
	PUNCTUATION_DOT_SHIFT,
	PUNCTUATION_RIGHT_SHIFT,
	PUNCTUATION_TOP_REFERENCE,
	QUOTES,
	TEMP,
	WIDTHS,
	BuildJob,
	FamilyConfig,
	OutlineDesign,
	family_weights,
	iter_styles,
	modified_codepoints,
	slanted_codepoints,
	variable_path,
)


@cache
def source_fingerprint():
	"""供体或许可证变化时禁止沿用旧轮廓"""
	return hashlib.sha256(
		"".join(sources.source_hashes().values()).encode()
	).hexdigest()


def outline_design(key: str, italic: bool) -> OutlineDesign:
	"""生成任务和核对缓存时使用同一组轮廓参数"""
	return {
		"codepoints": list(modified_codepoints(FAMILIES[key], italic)),
		"slanted_codepoints": list(slanted_codepoints(key, italic)),
		"punctuation_top_reference": PUNCTUATION_TOP_REFERENCE,
		"punctuation_dot_shift": PUNCTUATION_DOT_SHIFT,
		"punctuation_right_shift": PUNCTUATION_RIGHT_SHIFT[key],
		"outline_design_version": OUTLINE_DESIGN_VERSION,
		"source_fingerprint": source_fingerprint(),
	}


def prepare_jobs(
	key: str, config: FamilyConfig, italic: bool = False
) -> list[BuildJob]:
	"""按各重绘来源选择样式并准备全部宽度字重位置"""
	work = TEMP / key / ("italic" if italic else "normal")
	work.mkdir(parents=True, exist_ok=True)
	jobs: list[BuildJob] = []
	base_codepoints = tuple(map(ord, "*-.01>Ol`|—…"))
	if key == "serif":
		base_codepoints = (*base_codepoints, *QUOTES)
	with (
		sources.subset_font(
			variable_path(config["source"], italic), base_codepoints
		) as base,
		sources.subset_font(
			variable_path(config["cjk"]),
			(*PUNCTUATION, 0x6C, PUNCTUATION_TOP_REFERENCE),
		) as cjk,
		(
			sources.subset_font(variable_path("Noto_Serif", italic), QUOTES)
			if key != "serif"
			else nullcontext()
		) as quotes,
		(
			sources.subset_font(variable_path("Noto_Sans"), (0x2014,))
			if key == "mono"
			else nullcontext()
		) as em_dash,
	):
		for weight in family_weights(config):
			cjk_path = work / f"cjk-{weight}.otf"
			sources.instantiate(cjk, weight, 100, cjk_path)
			for width in WIDTHS:
				stem = f"{weight}-{width:g}"
				job: BuildJob = {
					**outline_design(key, italic),
					"family": key,
					"italic": italic,
					"weight": weight,
					"width": width,
					"base": sources.instantiate(
						base, weight, width, work / f"base-{stem}.otf"
					),
					"cjk": str(cjk_path),
					"italic_angle": base["post"].italicAngle,
					"caret_slope_rise": base["hhea"].caretSlopeRise,
					"caret_slope_run": base["hhea"].caretSlopeRun,
					"output": str(work / f"outlines-{stem}.json"),
				}
				if quotes is not None:
					job["quotes"] = sources.instantiate(
						quotes, weight, width, work / f"quotes-{stem}.otf"
					)
				if em_dash is not None:
					job["em_dash"] = sources.instantiate(
						em_dash, weight, width, work / f"em-dash-{stem}.otf"
					)
				jobs.append(job)
	return jobs


def validate_jobs(jobs: list[BuildJob]) -> None:
	"""拒绝缺失、重复或使用旧重绘设计的轮廓缓存"""
	expected = {
		(key, italic, weight, width)
		for key, config, italic in iter_styles(outlines_only=True)
		for weight in family_weights(config)
		for width in WIDTHS
	}
	actual = {
		(job["family"], job.get("italic"), job["weight"], job["width"]) for job in jobs
	}
	if actual != expected or len(jobs) != len(expected):
		raise ValueError(
			"Cached outlines do not cover all styles; rebuild without --reuse-outlines"
		)
	for job in jobs:
		design = outline_design(job["family"], job["italic"])
		if any(job.get(field) != value for field, value in design.items()):
			raise ValueError(
				"Cached outlines use an older style design; rebuild without --reuse-outlines"
			)
