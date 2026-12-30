#!/usr/bin/env bash
set -euo pipefail

release_dir="$PWD/sha1-fonts/temp/release"
mkdir -p "$release_dir"
stage=$(mktemp -d "$release_dir/package.XXXXXX")
trap 'rm -rf "$stage"' EXIT

root="$stage/sha1-fonts"
install -Dm644 nix/flake.nix sha1-fonts/{OFL.txt,manifest.json,verification.json} -t "$root"
# 只收录本次构建的完整字体。将Serif排在最后，让共用Sans SC轮廓的字体相邻
jq -er '.fonts | sort_by(.family == "Sha1 Serif", .file)[] | .file' sha1-fonts/manifest.json |
	while IFS= read -r file; do
		[[ $file =~ ^[^/]+\.otf$ ]]
		install -Dm644 "sha1-fonts/$file" "$root/$file"
		printf 'sha1-fonts/%s\n' "$file"
	done >"$stage/fonts.list"

# 固定顺序和元数据。单块压缩让64MiB字典跨IDE、Sans和Terminal复用中文轮廓
tar --no-recursion --mtime=@0 --owner=0 --group=0 --numeric-owner --mode='u+rwX,go+rX,go-w' \
	-cf - -C "$stage" sha1-fonts -T "$stage/fonts.list" \
	sha1-fonts/{OFL.txt,flake.nix,manifest.json,verification.json} |
	xz -T1 --lzma2=preset=9e,pb=0,lc=4 >"$stage/sha1-fonts.tar.xz"
mv "$stage/sha1-fonts.tar.xz" "$release_dir/"
