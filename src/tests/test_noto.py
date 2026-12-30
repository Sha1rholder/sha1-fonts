"""验证上游锁、缓存校验、供体与发布字体的实际轮廓格式"""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fontTools.ttLib import TTFont

import noto
from lib import DIST, SOURCES, TEMP, source_hashes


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


class OpenTypeTests(unittest.TestCase):
	def test_upstream_and_releases(self):
		manifest = json.loads((DIST / "manifest.json").read_text())
		self.assertEqual(manifest["upstream"], noto.inputs())
		self.assertEqual(manifest["sources_sha256"], source_hashes())
		sources = [SOURCES / name for name in source_hashes() if name.endswith(".otf")]
		outputs = [DIST / entry["file"] for entry in manifest["fonts"]]
		self.assertEqual(len(sources), 7)
		self.assertEqual(len(outputs), 6)
		self.assertTrue(all(path.parent == DIST / "complete" for path in outputs))
		for path in sources + outputs:
			with self.subTest(font=path.name), TTFont(path) as font:
				self.assertEqual(path.suffix, ".otf")
				self.assertEqual(font.sfntVersion, "OTTO")
				self.assertTrue({"CFF2", "HVAR", "fvar"} <= set(font.keys()))
				self.assertFalse({"glyf", "gvar", "loca"} & set(font.keys()))

	def test_static_donors(self):
		jobs = json.loads((TEMP / "jobs.json").read_text())
		paths = {
			Path(job[k])
			for job in jobs
			for k in ("base", "cjk", "quotes", "em_dash")
			if k in job
		}
		for path in paths:
			with self.subTest(font=path.name), TTFont(path) as font:
				self.assertEqual(path.suffix, ".otf")
				self.assertEqual(font.sfntVersion, "OTTO")
				self.assertIn("CFF ", font)
				self.assertNotIn("fvar", font)
