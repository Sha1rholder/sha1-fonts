"""组织来源准备、FontForge轮廓处理、变量合成和发布清单"""

import json
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor

import fontTools

import lib as sources
import noto
from lib import (
	DIST,
	FONTFORGE_SCRIPT,
	ROOT,
	TEMP,
	BuildJob,
	iter_styles,
	style_jobs,
)

from . import complete
from . import jobs as build_jobs


def prepare_outlines(reuse_outlines: bool = False) -> list[BuildJob]:
	"""准备或读取轮廓任务并检查缓存与当前设计一致"""
	jobs_path = TEMP / "jobs.json"
	if reuse_outlines:
		jobs = json.loads(jobs_path.read_text(encoding="ascii"))
	else:
		jobs = []
		for key, config, italic in iter_styles(outlines_only=True):
			print(
				f"Preparing {config['complete']} {'Italic' if italic else 'Roman'}",
				flush=True,
			)
			jobs.extend(build_jobs.prepare_jobs(key, config, italic))
		jobs_path.unlink(missing_ok=True)
		pending = TEMP / "pending.json"
		pending.write_text(json.dumps(jobs, indent=2) + "\n", encoding="ascii")
		with (TEMP / "fontforge.log").open("w", encoding="utf-8") as log:
			subprocess.run(
				[
					"fontforge",
					"-lang=py",
					"-script",
					str(FONTFORGE_SCRIPT),
					"_outlines",
					str(pending),
				],
				cwd=ROOT,
				stdout=log,
				stderr=subprocess.STDOUT,
				check=True,
			)
		pending.replace(jobs_path)
		print(f"FontForge prepared {len(jobs)} masters", flush=True)
	build_jobs.validate_jobs(jobs)
	return jobs


def build_fonts(reuse_outlines: bool = False) -> None:
	"""构建所有家族样式并确认来源未改写后发布清单"""
	for directory in (TEMP, DIST):
		directory.mkdir(parents=True, exist_ok=True)
	noto.prepare()
	before = sources.source_hashes()
	jobs = prepare_outlines(reuse_outlines)
	styles = list(iter_styles())
	with ProcessPoolExecutor(
		max_workers=min(len(styles), os.process_cpu_count() or 1)
	) as pool:
		builds = [
			pool.submit(
				complete.build_complete, config, style_jobs(jobs, key, italic), italic
			)
			for key, config, italic in styles
		]
		outputs = [build.result() for build in builds]
	sources.write_license()
	if before != sources.source_hashes():
		raise RuntimeError("An original source file changed during the build")
	manifest = {
		"fontforge_version": (TEMP / "fontforge-version.txt")
		.read_text(encoding="ascii")
		.strip(),
		"fonttools_version": fontTools.__version__,
		"fonts": outputs,
		"upstream": noto.inputs(),
		"sources_sha256": before,
	}
	(DIST / "manifest.json").write_text(
		json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="ascii"
	)
	print("Original font and license hashes are unchanged", flush=True)
