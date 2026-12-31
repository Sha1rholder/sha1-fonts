"""构建独立展示页；按需加载Sha1完整字体与Noto的可变子集"""

import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, cast

from fontTools import __version__, subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
OUTPUT = ROOT / "dist"
sys.path.insert(0, str(ROOT / "src"))
import noto
from lib import (
	DIST,
	EPOCH,
	FAMILIES,
	TEMP_ROOT,
	complete_font_path,
	italic_styles,
	license_paths,
	variable_path,
)

CACHE = TEMP_ROOT / "web-fonts"


def ranges(codepoints):
	"""将实际覆盖压缩成不重叠的闭区间"""
	result = []
	for point in sorted(set(codepoints)):
		if result and point == result[-1][1] + 1:
			result[-1][1] = point
		else:
			result.append([point, point])
	return result


class SampleText(HTMLParser):
	"""只提取字体样本，页面说明使用系统字体"""

	def __init__(self):
		super().__init__()
		self.points = set(range(0x20, 0x7F))
		self.in_textarea = False

	def handle_starttag(self, tag, attrs):
		attributes = dict(attrs)
		self.points.update(map(ord, attributes.get("data-text", "")))
		if tag == "textarea" and attributes.get("id") == "test-text":
			self.in_textarea = True

	def handle_endtag(self, tag):
		if tag == "textarea":
			self.in_textarea = False

	def handle_data(self, data):
		if self.in_textarea:
			self.points.update(map(ord, data))


def chunks_for(codepoints, seed):
	"""基础子集优先，其余按256码位区间分片"""
	points = set(codepoints)
	chunks = [points & seed] if points & seed else []
	buckets = {}
	for point in sorted(points - seed):
		buckets.setdefault(point // 256, set()).add(point)
	return chunks + list(buckets.values())


def best_cmap(font: TTFont) -> dict[int, str]:
	"""取得Unicode映射，缺失时立即终止构建或验证"""
	cmap = font.getBestCmap()
	if cmap is None:
		raise ValueError("Font has no Unicode cmap")
	return cmap


def encode_subset(source_bytes: bytes, path: Path, points):
	options = subset.Options(name_languages=["*"])
	options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14, 16, 17, 25]
	options.name_legacy = True
	with TTFont(io.BytesIO(source_bytes), recalcTimestamp=False) as font:
		expected_axes = {
			axis.axisTag: (axis.minValue, axis.maxValue) for axis in font["fvar"].axes
		}
		worker = subset.Subsetter(options=options)
		worker.populate(unicodes=points)
		worker.subset(font)
		# GSUB闭包可能保留同字形的其他Unicode别名，限制cmap以免跨片重叠
		for table in font["cmap"].tables:
			if table.isUnicode() and hasattr(table, "cmap"):
				table.cmap = {
					point: name for point, name in table.cmap.items() if point in points
				}
		assert set(best_cmap(font)) == set(points), f"Subset coverage mismatch: {path}"
		assert expected_axes == {
			axis.axisTag: (axis.minValue, axis.maxValue) for axis in font["fvar"].axes
		}
		font.flavor = "woff2"
		buffer = io.BytesIO()
		font.save(buffer)
		return buffer.getvalue()


def write_cached(path: Path, payload: bytes) -> None:
	"""原子写入缓存，避免中途失败留下残缺的WOFF2文件"""
	with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
		tmp_path = Path(tmp.name)
		tmp.write(payload)
	try:
		tmp_path.replace(path)
	except BaseException:
		tmp_path.unlink(missing_ok=True)
		raise


def build_source(task):
	key, path, seed, allow_local = task
	path = Path(path)
	raw_bytes = path.read_bytes()
	source_hash = hashlib.sha256(raw_bytes).hexdigest()
	with TTFont(io.BytesIO(raw_bytes)) as font:
		points = set(best_cmap(font))
		axes = {
			axis.axisTag: [axis.minValue, axis.maxValue] for axis in font["fvar"].axes
		}
		names = list(
			dict.fromkeys(font["name"].getDebugName(index) for index in (4, 6))
		)
	result = {
		"axes": axes,
		"ranges": ranges(points),
		"local": [name for name in names if name] if allow_local else [],
		"chunks": [],
	}
	for index, chunk in enumerate(chunks_for(points, seed)):
		cache_key = hashlib.sha256(
			f"v1/{__version__}/{source_hash}/{sorted(chunk)}".encode()
		).hexdigest()
		cached = CACHE / f"{cache_key}.woff2"
		if not cached.exists():
			write_cached(cached, encode_subset(raw_bytes, path, chunk))
		data = cached.read_bytes()
		filename = f"fonts/{key}-{hashlib.sha256(data).hexdigest()[:12]}.woff2"
		shutil.copyfile(cached, OUTPUT / filename)
		result["chunks"].append(
			{
				"file": filename,
				"ranges": ranges(chunk),
				"bytes": len(data),
				"base": index == 0,
			}
		)
	print(f"{key}: {len(result['chunks'])} subsets", flush=True)
	return key, result


def coverage_guard(points, width):
	"""检测字体通过size-adjust产生不同步进，确认本地字符覆盖"""
	builder = FontBuilder(1000, isTTF=False)
	# 循环使用一组连续GID，让cmap格式4在大字符集下仍可按区间压缩
	names = [f"guard{i}" for i in range(256)]
	order = [".notdef", *names]
	builder.setupGlyphOrder(order)
	pen = T2CharStringPen(width, None)
	pen.moveTo((50, 0))
	pen.lineTo((width - 50, 0))
	pen.lineTo((width - 50, 700))
	pen.lineTo((50, 700))
	pen.closePath()
	builder.setupCFF(
		f"Sha1CoverageGuard{width}",
		{},
		{
			".notdef": T2CharStringPen(width, None).getCharString(),
			**dict.fromkeys(names, pen.getCharString()),
		},
		{},
	)
	builder.setupHorizontalMetrics(
		{".notdef": (width, 0), **dict.fromkeys(names, (width, 50))}
	)
	builder.setupHorizontalHeader(ascent=1000, descent=-200)
	builder.setupCharacterMap({cp: names[cp % len(names)] for cp in sorted(points)})
	builder.setupNameTable(
		{
			"familyName": f"Sha1 Coverage Guard {width}",
			"styleName": "Regular",
			"uniqueFontIdentifier": f"Sha1CoverageGuard{width}",
			"fullName": f"Sha1 Coverage Guard {width}",
			"psName": f"Sha1CoverageGuard{width}",
		}
	)
	builder.setupOS2(
		sTypoAscender=1000, sTypoDescender=-200, usWinAscent=1000, usWinDescent=200
	)
	builder.setupPost(keepGlyphNames=False)
	builder.font.recalcTimestamp = False
	head = cast(Any, builder.font["head"])
	head.created = head.modified = EPOCH
	builder.font.flavor = "woff2"
	buffer = io.BytesIO()
	builder.font.save(buffer)
	return buffer.getvalue()


def versioned_url(filename: str) -> str:
	digest = hashlib.sha256((OUTPUT / filename).read_bytes()).hexdigest()[:12]
	return f"{filename}?v={digest}"


def main():
	if not (DIST / "OFL.txt").is_file():
		raise SystemExit("Missing sha1-fonts/OFL.txt; rebuild the fonts first")
	noto.prepare()
	parser = SampleText()
	parser.feed((WEB / "index.html").read_text(encoding="utf-8"))
	OUTPUT.mkdir(exist_ok=True)
	(OUTPUT / "fonts").mkdir(exist_ok=True)
	(OUTPUT / "licenses").mkdir(exist_ok=True)
	CACHE.mkdir(parents=True, exist_ok=True)
	tasks, families = {}, {}
	for key, config in FAMILIES.items():
		# IDE和Terminal共用原版对照，Sha1侧只从完整字体提取字形
		latin = config["source"] + "-web"
		cjk = config["cjk"] + "-web"
		family = {"complete": f"{key}-complete", "latin": latin, "cjk": cjk}
		tasks[cjk] = (cjk, str(variable_path(config["cjk"])), parser.points, True)
		for italic in italic_styles(key):
			suffix = "-italic" if italic else ""
			path = complete_font_path(config, italic)
			if not path.is_file():
				raise SystemExit(
					f"Missing {path}. Run: uv run python src/main.py build"
				)
			source = latin + suffix
			derived = family["complete"] + suffix
			tasks[source] = (
				source,
				str(variable_path(config["source"], italic)),
				parser.points,
				True,
			)
			tasks[derived] = (derived, str(path), parser.points, False)
			if italic:
				family.update({"completeItalic": derived, "latinItalic": source})
		families[key] = family
	with ProcessPoolExecutor(
		max_workers=min(len(tasks), os.process_cpu_count() or 1)
	) as pool:
		fonts = dict(pool.map(build_source, tasks.values()))
	all_points = {
		point
		for font in fonts.values()
		for start, end in font["ranges"]
		for point in range(start, end + 1)
	}
	guard = coverage_guard(all_points, 400)
	guard_file = f"fonts/coverage-guard-{hashlib.sha256(guard).hexdigest()[:12]}.woff2"
	(OUTPUT / guard_file).write_bytes(guard)
	manifest = {
		"families": families,
		"fonts": fonts,
		"guard": {"file": guard_file, "bytes": len(guard)},
	}
	(OUTPUT / "fonts.json").write_text(
		json.dumps(manifest, ensure_ascii=False, separators=(",", ":")) + "\n",
		encoding="utf-8",
	)
	# 先更新脚本里的字体清单地址，再按最终产物计算页面引用的版本
	script = (WEB / "app.js").read_text(encoding="utf-8")
	script = script.replace('"fonts.json"', f'"{versioned_url("fonts.json")}"')
	(OUTPUT / "app.js").write_text(script, encoding="utf-8")
	shutil.copyfile(WEB / "style.css", OUTPUT / "style.css")
	html = (WEB / "index.html").read_text(encoding="utf-8")
	for filename in ("style.css", "app.js"):
		html = html.replace(f'"{filename}"', f'"{versioned_url(filename)}"')
	(OUTPUT / "index.html").write_text(html, encoding="utf-8")
	shutil.copyfile(DIST / "OFL.txt", OUTPUT / "licenses" / "Sha1-OFL.txt")
	for license_file in license_paths():
		shutil.copyfile(license_file, OUTPUT / "licenses" / license_file.name)
	used = {chunk["file"] for font in fonts.values() for chunk in font["chunks"]}
	used.add(guard_file)
	for artifact in (OUTPUT / "fonts").glob("*.woff2"):
		if artifact.relative_to(OUTPUT).as_posix() not in used:
			artifact.unlink()
	base_bytes = sum(
		font["chunks"][0]["bytes"] for key, font in fonts.items() if "italic" not in key
	)
	print(
		f"Built {OUTPUT}\nNormal base fonts: {base_bytes:,} bytes; manifest: {(OUTPUT / 'fonts.json').stat().st_size:,} bytes"
	)


if __name__ == "__main__":
	main()
