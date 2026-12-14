"""核对发布样式和发布编号隔离"""

import json
import os
import unittest
from io import BytesIO
from unittest.mock import patch

from fontTools.ttLib import TTFont

from build.masters import master_font
from lib import DIST, FAMILIES, TEMP, variable_path


def master_bytes(job, number):
	config = FAMILIES[job["family"]]
	with (
		patch.dict(os.environ, SHA1_RELEASE_NUMBER=number),
		TTFont(variable_path(config["source"], job["italic"])) as original,
		master_font(job, config, original) as font,
	):
		output = BytesIO()
		font.save(output)
		return output.getvalue()


class ReleaseMetadataTests(unittest.TestCase):
	def test_release_report(self):
		report = json.loads((DIST / "verification.json").read_text())
		self.assertNotIn("version", report)
		self.assertCountEqual(
			[(font["family"], font["style"]) for font in report["fonts"]],
			[
				("Sha1 Sans Patch", "normal"),
				("Sha1 Sans Patch", "italic"),
				("Sha1 Sans Mono Patch", "normal"),
				("Sha1 Serif Patch", "normal"),
				("Sha1 Serif Patch", "italic"),
			],
		)

	def test_release_number_does_not_change_font_bytes(self):
		job = json.loads((TEMP / "jobs.json").read_text())[0]
		self.assertEqual(master_bytes(job, "1"), master_bytes(job, "42"))
