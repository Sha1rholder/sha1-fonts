"""按锁文件准备上游Glyphs源码、可变OTF和许可证"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fontTools.ttLib import TTFont

from lib import (
	EPOCH,
	ROOT,
	SOURCES,
	TEMP_ROOT,
	iter_styles,
	source_hashes,
	variable_path,
)

LOCK = ROOT / "noto.lock.toml"
DOWNLOADS = TEMP_ROOT / "downloads"
STAMP = SOURCES / "inputs.json"


def inputs():
	return tomllib.loads(LOCK.read_text(encoding="utf-8"))


def download(url: str, sha256: str) -> Path:
	"""下载和缓存都按内容校验，失败时不留下半个文件"""
	path = DOWNLOADS / sha256
	if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == sha256:
		return path
	print(f"Fetching {url}", flush=True)
	DOWNLOADS.mkdir(parents=True, exist_ok=True)
	with tempfile.TemporaryDirectory(dir=DOWNLOADS) as tmp:
		staged = Path(tmp) / "download"
		subprocess.run(
			[
				"curl",
				"--fail",
				"--location",
				"--silent",
				"--show-error",
				"--retry",
				"3",
				"--max-time",
				"180",
				"--output",
				str(staged),
				url,
			],
			check=True,
		)
		if hashlib.sha256(staged.read_bytes()).hexdigest() != sha256:
			raise ValueError(f"SHA-256 mismatch: {url}")
		staged.replace(path)
	return path


def compile_latin(package: Path) -> None:
	output = package.with_suffix(".otf")
	print(f"Compiling {package.name}", flush=True)
	subprocess.run(
		[
			sys.executable,
			"-m",
			"fontmake",
			"-g",
			str(package),
			"-o",
			"variable-cff2",
			"--output-path",
			str(output),
			"--verbose",
			"ERROR",
		],
		cwd=package.parent,
		check=True,
		env={
			**os.environ,
			"SOURCE_DATE_EPOCH": str(EPOCH - 2082844800),
			"PYTHONHASHSEED": "0",
		},
	)
	output.replace(SOURCES / output.name)


def prepare_latin(lock):
	rev = lock["revision"]
	archive = download(
		f"https://codeload.github.com/{lock['repository']}/tar.gz/{rev}", lock["sha256"]
	)
	with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as tmp:
		with tarfile.open(archive, "r:gz") as tar:
			tar.extractall(tmp, filter="data")
		root = Path(tmp) / f"{lock['repository'].split('/')[-1]}-{rev}"
		packages = []
		for _, config, italic in iter_styles(outlines_only=True):
			name = config["source"]
			packages.append(
				root
				/ "sources"
				/ variable_path(name, italic).with_suffix(".glyphspackage").name
			)
			if not italic:
				shutil.copyfile(root / "OFL.txt", SOURCES / f"{name}-OFL.txt")
		with ThreadPoolExecutor(
			max_workers=min(len(packages), os.process_cpu_count() or 1)
		) as pool:
			list(pool.map(compile_latin, packages))


def prepare_cjk(lock):
	base = f"https://raw.githubusercontent.com/{lock['repository']}/{lock['revision']}"
	files = {
		path: download(f"{base}/{path}", digest)
		for path, digest in lock["files"].items()
	}
	for path, source in files.items():
		if not path.endswith(".otf"):
			continue
		family = path.split("/")[0]
		name = f"Noto_{family}_SC"
		shutil.copyfile(source, variable_path(name))
		# 上游LICENSE只含OFL正文，版权行保存在OTF的name表中
		with TTFont(source) as font:
			notice = font["name"].getDebugName(0)
			if not notice:
				raise ValueError(f"Missing copyright: {path}")
		license_text = files[f"{family}/LICENSE"].read_text(encoding="utf-8")
		(SOURCES / f"{name}-OFL.txt").write_text(
			f"{notice}\n\n{license_text}", encoding="utf-8"
		)


def prepare():
	"""仅当工具、上游输入或缓存内容变化时重新准备供体"""
	SOURCES.mkdir(parents=True, exist_ok=True)
	inputs_config = json.dumps(
		{
			"epoch": EPOCH,
			"styles": [
				(config["source"], config["cjk"], italic)
				for _, config, italic in iter_styles(outlines_only=True)
			],
		},
		sort_keys=True,
	).encode()
	key = hashlib.sha256(
		LOCK.read_bytes()
		+ (ROOT / "uv.lock").read_bytes()
		+ Path(__file__).read_bytes()
		+ inputs_config
	).hexdigest()
	try:
		if json.loads(STAMP.read_text(encoding="utf-8")) == {
			"key": key,
			"files": source_hashes(),
		}:
			return
	except FileNotFoundError, json.JSONDecodeError:
		pass
	lock = inputs()
	prepare_cjk(lock["cjk"])
	prepare_latin(lock["latin"])
	STAMP.write_text(
		json.dumps({"key": key, "files": source_hashes()}, indent=2) + "\n",
		encoding="utf-8",
	)
