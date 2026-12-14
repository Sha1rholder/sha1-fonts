"""从仓库外启动普通Python入口"""

import subprocess
import sys
import tempfile
import unittest

from lib import ROOT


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
