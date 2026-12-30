"""准备Noto供体、构建Sha1可变OTF或单独验证现有产物"""

import argparse
import logging
import sys
from pathlib import Path


def main() -> None:
	# FontForge嵌入的Python只导入轮廓处理模块，不加载uv环境中的构建工具
	if sys.argv[1:2] == ["_outlines"]:
		from outlines.pipeline import run_jobs

		run_jobs(Path(sys.argv[2]))
		return

	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument(
		"command",
		nargs="?",
		choices=("prepare", "build", "verify"),
		default="build",
		help="prepare只准备供体，build构建并验证（默认），verify只验证",
	)
	parser.add_argument(
		"--reuse-outlines",
		action="store_true",
		help="构建时复用已有的FontForge轮廓",
	)
	args = parser.parse_args()
	if args.reuse_outlines and args.command != "build":
		parser.error("--reuse-outlines只能与build一起使用")
	logging.basicConfig(level=logging.ERROR)
	if args.command == "prepare":
		from noto import prepare

		prepare()
		return
	if args.command == "build":
		from build.pipeline import build_fonts

		build_fonts(reuse_outlines=args.reuse_outlines)

	from verification.runner import main as verify

	verify()


if __name__ == "__main__":
	main()
