"""校验真实网页字体资产，防止子集遗漏或可变字体静态化"""

import hashlib
import io
import json
import unittest

from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont

from web.build import (
	OUTPUT,
	WEB,
	SampleText,
	best_cmap,
	chunks_for,
	ranges,
)


class WebAssets(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.manifest = json.loads((OUTPUT / "fonts.json").read_text())

	def test_asset_urls_match_built_content(self):
		for parent, reference, filename in (
			("index.html", 'href="{}"', "style.css"),
			("index.html", 'src="{}"', "app.js"),
			("app.js", 'fetch("{}")', "fonts.json"),
		):
			with self.subTest(asset=filename):
				content = (OUTPUT / parent).read_text(encoding="utf-8")
				digest = hashlib.sha256((OUTPUT / filename).read_bytes()).hexdigest()[
					:12
				]
				self.assertIn(reference.format(f"{filename}?v={digest}"), content)
				self.assertNotIn(reference.format(filename), content)

	def test_all_subsets_cover_manifest_and_keep_axes(self):
		from lib import iter_styles

		names = {
			self.manifest["families"][family][
				"completeItalic" if italic else "complete"
			]: config["complete"]
			for family, config, italic in iter_styles()
		}
		for key, source in self.manifest["fonts"].items():
			with self.subTest(source=key):
				seen = set()
				for chunk in source["chunks"]:
					data = (OUTPUT / chunk["file"]).read_bytes()
					self.assertEqual(len(data), chunk["bytes"])
					with TTFont(io.BytesIO(data)) as font:
						if key in names:
							self.assertEqual(font["name"].getDebugName(1), names[key])
							self.assertEqual(font["name"].getDebugName(16), names[key])
						points = set(best_cmap(font))
						self.assertEqual(ranges(points), chunk["ranges"])
						self.assertFalse(seen & points)
						seen.update(points)
						self.assertEqual(
							{
								axis.axisTag: [axis.minValue, axis.maxValue]
								for axis in font["fvar"].axes
							},
							source["axes"],
						)
						self.assertIn("CFF2", font)
						self.assertEqual(font.sfntVersion, "OTTO")
				self.assertEqual(ranges(seen), source["ranges"])

	def test_fixed_samples_do_not_need_extra_shards(self):
		parser = SampleText()
		parser.feed((WEB / "index.html").read_text())
		for source in self.manifest["fonts"].values():
			all_points = {
				point
				for start, end in source["ranges"]
				for point in range(start, end + 1)
			}
			base_points = {
				point
				for start, end in source["chunks"][0]["ranges"]
				for point in range(start, end + 1)
			}
			self.assertLessEqual(all_points & parser.points, base_points)

	def test_complete_instances_match_otf_after_conversion(self):
		from lib import complete_font_path, iter_styles

		for family, config, italic in iter_styles():
			entry = self.manifest["families"][family]
			key = entry["completeItalic" if italic else "complete"]
			source = self.manifest["fonts"][key]
			self.assertEqual(source["local"], [])
			woff = OUTPUT / source["chunks"][0]["file"]
			with (
				TTFont(woff) as web_font,
				TTFont(complete_font_path(config, italic)) as desktop,
			):
				self.assertEqual(source["ranges"], ranges(best_cmap(desktop)))
				for weight, width in ((400, 100), (700, 75)):
					location = {"wght": weight, "wdth": width}
					web_set = web_font.getGlyphSet(location=location)
					desktop_set = desktop.getGlyphSet(location=location)
					for point, name in best_cmap(web_font).items():
						original = desktop_set[best_cmap(desktop)[point]]
						glyph = web_set[name]
						self.assertEqual(glyph.width, original.width)
						actual, expected = RecordingPen(), RecordingPen()
						glyph.draw(actual)
						original.draw(expected)
						self.assertEqual(actual.value, expected.value)

	def test_terminal_grid(self):
		source = self.manifest["fonts"]["terminal-complete"]
		with TTFont(OUTPUT / source["chunks"][0]["file"]) as font:
			cmap = best_cmap(font)
			for location in ({"wght": 100, "wdth": 62.5}, {"wght": 650, "wdth": 81.25}):
				glyphs = font.getGlyphSet(location=location)
				for text, width in (("0—…", 600), ("文件（）：；！？", 1200)):
					for char in text:
						self.assertEqual(glyphs[cmap[ord(char)]].width, width)

	def test_only_woff2_and_all_licenses_are_packaged(self):
		for source in self.manifest["fonts"].values():
			for chunk in source["chunks"]:
				self.assertTrue(chunk["file"].startswith("fonts/"))
				self.assertTrue(chunk["file"].endswith(".woff2"))
		self.assertEqual(len(list((OUTPUT / "licenses").glob("*.txt"))), 6)
		self.assertEqual({p.suffix for p in (OUTPUT / "fonts").iterdir()}, {".woff2"})

	def test_local_coverage_guard_covers_every_source(self):
		points = {
			point
			for source in self.manifest["fonts"].values()
			for start, end in source["ranges"]
			for point in range(start, end + 1)
		}
		with TTFont(OUTPUT / self.manifest["guard"]["file"]) as font:
			self.assertIn("CFF ", font)
			self.assertEqual(set(best_cmap(font)), points)
			self.assertTrue(any(table.format == 12 for table in font["cmap"].tables))
			self.assertEqual(
				{font["hmtx"].metrics[name][0] for name in best_cmap(font).values()},
				{400},
			)
			self.assertLess(self.manifest["guard"]["bytes"], 100_000)

	def test_sparse_shards_are_disjoint_and_skip_empty_buckets(self):
		points = {0x41, 0x4E00, 0x4EFF, 0x4F00, 0x20000}
		chunks = chunks_for(points, {0x41, 0x4E00})
		self.assertEqual(chunks, [{0x41, 0x4E00}, {0x4EFF}, {0x4F00}, {0x20000}])


if __name__ == "__main__":
	unittest.main()
