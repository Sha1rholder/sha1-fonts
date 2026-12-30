"""核验下载缓存、静态供体实例化、轮廓缓存校验与CLI入口"""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

from fontTools.ttLib import TTFont

import noto
from build.jobs import outline_design, validate_jobs
from lib import ROOT, TEMP, instantiate, subset_font, variable_path


class DownloadTests(unittest.TestCase):
	def test_checked_cache_and_recovery(self):
		payload = b"locked font"
		digest = hashlib.sha256(payload).hexdigest()
		with (
			tempfile.TemporaryDirectory() as tmp,
			patch.object(noto, "DOWNLOADS", Path(tmp)),
			patch("noto.subprocess.run") as curl,
		):

			def fetch(args, **kwargs):
				Path(args[args.index("--output") + 1]).write_bytes(payload)

			curl.side_effect = fetch
			url = "https://example.invalid/font.otf"
			path = noto.download(url, digest)
			self.assertEqual(noto.download(url, digest), path)
			curl.assert_called_once()
			path.write_bytes(b"corrupted")
			self.assertEqual(noto.download(url, digest).read_bytes(), payload)
			self.assertEqual(curl.call_count, 2)
			with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
				noto.download(url, "0" * 64)
			self.assertFalse((Path(tmp) / ("0" * 64)).exists())


class JobCacheTests(unittest.TestCase):
	def setUp(self):
		self.jobs = json.loads((TEMP / "jobs.json").read_text(encoding="ascii"))
		validate_jobs(self.jobs)

	def test_invalid_grid(self):
		jobs = self.jobs
		for invalid in (jobs[:-1], [*jobs, jobs[0]], [*jobs[:-1], jobs[0]]):
			with (
				self.subTest(size=len(invalid)),
				self.assertRaisesRegex(ValueError, "do not cover all styles"),
			):
				validate_jobs(invalid)

	def test_outdated_design(self):
		first, *rest = self.jobs
		design = outline_design(first["family"], first["italic"])
		for field, value in design.items():
			if isinstance(value, list):
				changed: Any = [*value, 0x20]
			elif isinstance(value, str):
				changed = "stale"
			elif isinstance(value, (int, float)):
				changed = value + 1
			else:
				self.fail(f"Unexpected design field type: {field}")
			with (
				self.subTest(field=field, kind="changed"),
				self.assertRaisesRegex(ValueError, "older style design"),
			):
				validate_jobs([{**first, field: changed}, *rest])
		missing: Any = dict(first)
		del missing["outline_design_version"]
		with (
			self.subTest(field="outline_design_version", kind="missing"),
			self.assertRaisesRegex(ValueError, "older style design"),
		):
			validate_jobs([missing, *rest])


class RuntimeBoundaryTests(unittest.TestCase):
	def test_build_help(self):
		with tempfile.TemporaryDirectory() as directory:
			result = subprocess.run(
				[sys.executable, ROOT / "src/main.py", "--help"],
				cwd=directory,
				stdout=subprocess.PIPE,
				text=True,
				check=True,
			)
		self.assertIn("--reuse-outlines", result.stdout)

	def test_instantiate_produces_static_cff(self):
		with (
			tempfile.TemporaryDirectory() as directory,
			subset_font(variable_path("Noto_Sans"), (0x41,)) as subset,
		):
			out = Path(directory) / "donor.otf"
			instantiate(subset, 400, 100, out)
			with TTFont(out) as font:
				self.assertEqual(font.sfntVersion, "OTTO")
				self.assertIn("CFF ", font)
				self.assertNotIn("fvar", font)
