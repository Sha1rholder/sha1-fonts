"""确认不能复用残缺或过时的轮廓缓存"""

import json
import unittest

from build.jobs import validate_jobs
from lib import TEMP


class JobCacheTests(unittest.TestCase):
	def setUp(self):
		self.jobs = json.loads((TEMP / "jobs.json").read_text())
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
		for field in (
			"codepoints",
			"slanted_codepoints",
			"outline_design_version",
			"punctuation_top_reference",
			"punctuation_dot_shift",
			"punctuation_right_shift_fraction",
		):
			value = first[field]
			changed = [*value, 0x20] if isinstance(value, list) else value + 1
			with (
				self.subTest(field=field),
				self.assertRaisesRegex(ValueError, "older style design"),
			):
				validate_jobs([{**first, field: changed}, *rest])

	def test_missing_design_version(self):
		del self.jobs[0]["outline_design_version"]
		with self.assertRaisesRegex(ValueError, "older style design"):
			validate_jobs(self.jobs)

	def test_outdated_sources(self):
		self.jobs[0]["source_fingerprint"] = "stale"
		with self.assertRaisesRegex(ValueError, "older style design"):
			validate_jobs(self.jobs)
