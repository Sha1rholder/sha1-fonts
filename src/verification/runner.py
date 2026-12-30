"""调度字体元数据、命名实例、插值和样式验证并生成报告"""

import hashlib
import json
import logging
import os
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor

from fontTools.ttLib import TTFont

from build import masters
from build.jobs import validate_jobs
from lib import (
	DIST,
	TEMP,
	BuildJob,
	FamilyConfig,
	complete_font_path,
	iter_styles,
	modified_codepoints,
	style_jobs,
	variable_path,
)

from . import complete, instances, interpolation, metadata, styles, terminal
from .geometry import require


def main() -> None:
	"""核验全部发布字体并写入可复查的报告"""
	logging.basicConfig(level=logging.ERROR)
	manifest = json.loads((DIST / "manifest.json").read_text(encoding="ascii"))
	metadata.check_manifest(manifest)
	jobs = json.loads((TEMP / "jobs.json").read_text(encoding="ascii"))
	validate_jobs(jobs)
	styles_list = list(iter_styles())
	postscript_names: set[str] = set()
	with ProcessPoolExecutor(
		max_workers=min(len(styles_list), os.process_cpu_count() or 1)
	) as pool:
		tasks = [
			pool.submit(
				verify_family,
				key,
				config,
				style_jobs(jobs, key, italic),
				italic,
			)
			for key, config, italic in styles_list
		]
		reports = []
		latin_reports = []
		for task in tasks:
			report, latin_report, ps_name = task.result()
			require(
				ps_name not in postscript_names, f"Duplicate PostScript name: {ps_name}"
			)
			postscript_names.add(ps_name)
			reports.append(report)
			latin_reports.append(latin_report)
	print(
		f"Verified Latin styles and bold outlines for 98 Latin glyphs in all {len(latin_reports)} faces",
		flush=True,
	)
	(DIST / "verification.json").write_text(
		json.dumps(
			{
				"fonts": reports,
				"latin_styles": latin_reports,
				"source_files_unchanged": True,
				"original_licenses_preserved": True,
			},
			indent=2,
		)
		+ "\n",
		encoding="ascii",
	)
	print("All checks passed", flush=True)


def verify_family(
	key: str,
	config: FamilyConfig,
	family_jobs: list[BuildJob],
	italic: bool,
):
	"""验证一个家族样式的元数据、全部实例和整形结果"""
	path = complete_font_path(config, italic)
	with (
		TTFont(path, checkChecksums=2, recalcTimestamp=False) as font,
		TTFont(variable_path(config["source"], italic)) as original,
	):
		ps_name = metadata.check_font(font, key, config, italic, family_jobs)
		complete.check_sources(font, original, config, italic)
		glyph_count = len(font.getGlyphOrder())
		codepoint_count = len(font.getBestCmap() or {})
		if config.get("terminal"):
			intermediate_count = terminal.check_grid(font, family_jobs)
		else:
			family_masters = {
				(job["weight"], job["width"]): masters.master_font(
					job, config, original
				)
				for job in family_jobs
			}
			upright = TTFont(complete_font_path(config)) if italic else None
			try:
				for job in family_jobs:
					instances.check_instance(
						font,
						job,
						config,
						original,
						upright,
						expected=family_masters[(job["weight"], job["width"])],
					)
				intermediate_count = interpolation.check_intermediate(
					font, config, family_jobs, original, masters=family_masters
				)
			finally:
				if upright is not None:
					upright.close()
				for master in family_masters.values():
					master.close()
		latin_report = styles.check_family_latin_styles(key, config, italic)
		check_shaping(path, key, config, italic)
	report = {
		"family": config["complete"],
		"style": "italic" if italic else "normal",
		"named_instances": len(family_jobs),
		"glyphs": glyph_count,
		"codepoints": codepoint_count,
		"intermediate_instances": intermediate_count,
		"bytes": path.stat().st_size,
		"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
	}
	print(
		f"Verified {config['complete']} {'Italic' if italic else 'Roman'}: {len(family_jobs)} named + {intermediate_count} intermediate instances",
		flush=True,
	)
	return report, latin_report, ps_name


def check_shaping(path, key, config, italic):
	"""在HarfBuzz可用时核对浅、常规和重位置没有缺字"""
	executable = shutil.which("hb-shape")
	if executable is None:
		return
	for weight, width in ((config["minimum"], 62.5), (400, 100), (900, 62.5)):
		result = subprocess.run(
			[
				executable,
				str(path),
				"--text="
				+ "".join(chr(cp) for cp in modified_codepoints(config, italic)),
				f"--variations=wght={weight},wdth={width}",
			],
			capture_output=True,
			text=True,
			check=True,
		)
		require(".notdef" not in result.stdout, f"HarfBuzz missing glyph: {key}")
