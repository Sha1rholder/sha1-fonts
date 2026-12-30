#!/usr/bin/env bash
set -euo pipefail

release_dir="$PWD/Sha1/temp/release"
mkdir -p "$release_dir"
stage=$(mktemp -d "$release_dir/package.XXXXXX")
trap 'rm -rf "$stage"' EXIT

root="$stage/Sha1"
install -Dm644 nix/flake.nix Sha1/{OFL.txt,manifest.json,verification.json} -t "$root"
# 只收录本次构建的完整字体。将Serif排在最后，让共用Sans SC轮廓的字体相邻
jq -er '.fonts | sort_by(.family == "Sha1 Serif", .file)[] | .file' Sha1/manifest.json |
	while IFS= read -r file; do
		[[ $file =~ ^complete/[^/]+\.otf$ ]]
		install -Dm644 "Sha1/$file" "$root/$file"
		printf 'Sha1/%s\n' "$file"
	done >"$stage/fonts.list"

# 固定顺序和元数据。单块压缩让64MiB字典跨Sans和IDE复用中文轮廓
tar --no-recursion --mtime=@0 --owner=0 --group=0 --numeric-owner --mode='u+rwX,go+rX,go-w' \
	-cf - -C "$stage" Sha1 Sha1/complete -T "$stage/fonts.list" \
	Sha1/{OFL.txt,flake.nix,manifest.json,verification.json} |
	xz -T1 --lzma2=preset=9e,pb=0,lc=4 >"$stage/sha1-fonts.tar.xz"
mv "$stage/sha1-fonts.tar.xz" "$release_dir/"
