"""核对发布样式和发布编号隔离"""

import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from build.complete import build_complete
from lib import DIST, FAMILIES, TEMP, style_jobs


def font_bytes(jobs, number):
	"""用体积较小的真实斜体文件验证发布编号不影响产物"""
	with TemporaryDirectory(dir=TEMP) as directory:
		path = Path(directory) / "font.otf"
		with (
			patch.dict(os.environ, SHA1_RELEASE_NUMBER=number),
			patch("build.complete.complete_font_path", return_value=path),
		):
			build_complete(FAMILIES["sans"], style_jobs(jobs, "sans", True), True)
		return path.read_bytes()


class ReleaseMetadataTests(unittest.TestCase):
	def test_release_report(self):
		report = json.loads((DIST / "verification.json").read_text())
		self.assertNotIn("version", report)
		self.assertCountEqual(
			[(font["family"], font["style"]) for font in report["fonts"]],
			[
				("Sha1 Sans", "normal"),
				("Sha1 Sans", "italic"),
				("Sha1 IDE", "normal"),
				("Sha1 Terminal", "normal"),
				("Sha1 Serif", "normal"),
				("Sha1 Serif", "italic"),
			],
		)

	def test_release_number_does_not_change_font_bytes(self):
		jobs = json.loads((TEMP / "jobs.json").read_text())
		self.assertEqual(font_bytes(jobs, "1"), font_bytes(jobs, "42"))
