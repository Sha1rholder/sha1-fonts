"""核验命名实例与静态母版的一致性并调度各类字形检查"""

from fontTools.ttLib import TTFont

from build import masters
from lib import PUNCTUATION_RIGHT_SHIFT, BuildJob, FamilyConfig

from . import custom, interpolation, latin, punctuation, styles
from .geometry import best_cmap


def check_instance(
	font: TTFont,
	job: BuildJob,
	config: FamilyConfig,
	original: TTFont,
	upright: TTFont | None = None,
	expected: TTFont | None = None,
) -> None:
	"""比较发布字体与母版并检查独立几何约束"""
	position = f"{job['family']} {'Italic' if job['italic'] else 'Roman'} {job['weight']} {job['width']}"
	location = {"wght": job["weight"], "wdth": job["width"]}
	latin.check_hyphen(font, location)
	instance = interpolation.sample(
		font,
		location,
		rounded=True,
		codepoints=job["codepoints"],
	)
	owned_expected = expected is None
	if expected is None:
		expected = masters.master_font(job, config, font)
	base = TTFont(job["base"])
	cjk = TTFont(job["cjk"])
	cmap = best_cmap(instance)
	interpolation.check_named_instance(instance, expected, original, position)
	actual_instance = instance
	instance = (
		styles.upright_geometry(instance, job)
		if job["slanted_codepoints"]
		else instance
	)
	latin.check_middle_alignment(instance, base, position)
	latin.check_backtick(instance, base, position)
	latin.check_ellipsis(instance, base, cjk, position)
	if not job["italic"]:
		shift = PUNCTUATION_RIGHT_SHIFT[job["family"]]
		punctuation.check_punctuation(instance, cjk, position, shift)
		punctuation.check_shifted_cjk_punctuation(instance, cjk, position, shift)
		punctuation.check_parentheses(instance, cjk, position)
	if 0x4F in cmap:
		custom.check_o(instance, base, position)
	if 0x7C in cmap:
		latin.check_bar(instance, base, position)
	if 0x31 in cmap:
		latin.check_one(instance, base, job["family"], position)
	quotes = TTFont(job["quotes"]) if job.get("quotes") else None
	styles.check_style_sources(job, base, cjk, quotes)
	em_dash = TTFont(job["em_dash"]) if job.get("em_dash") else base
	latin.check_em_dash(instance, em_dash, position)
	if em_dash is not base:
		em_dash.close()
	if quotes is not None:
		latin.check_quotes(instance, quotes, job["family"], position)
	elif job["family"] == "serif":
		latin.check_quotes(instance, base, job["family"], position)
	if job["family"] == "sans" and 0x6C in cmap:
		latin.check_sans_l(instance, cjk, position)
	if job["family"] == "mono":
		latin.check_mono_letters(instance, base, position)
	latin.check_zero(instance, base, job["family"], position)
	if upright is not None:
		with interpolation.sample(
			upright,
			location,
			rounded=True,
			codepoints=job["codepoints"],
		) as reference:
			styles.check_italic_coverage(actual_instance, reference, job)
	if instance is not actual_instance:
		actual_instance.close()
	for resource in (instance, expected if owned_expected else None, base, cjk, quotes):
		if resource is not None:
			resource.close()
