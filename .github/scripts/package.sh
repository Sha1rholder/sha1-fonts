#!/usr/bin/env bash
set -euo pipefail
shopt -s failglob

release_dir="$PWD/Sha1/temp/release"
mkdir -p "$release_dir"
stage=$(mktemp -d "$release_dir/package.XXXXXX")
trap 'rm -rf "$stage"' EXIT

root="$stage/Sha1"
install -Dm644 flake.nix flake.lock Sha1/{OFL.txt,manifest.json,verification.json} -t "$root"
for kind in complete patch; do
	install -Dm644 Sha1/"$kind"/*.otf -t "$root/$kind"
done

# 固定顺序和元数据。单块压缩让64MiB字典跨Sans和Mono复用中文轮廓
tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner --mode='u+rwX,go+rX,go-w' \
	-cf - -C "$stage" Sha1 |
	xz -T1 --lzma2=preset=9e,pb=0,lc=4 >"$stage/sha1-fonts.tar.xz"
mv "$stage/sha1-fonts.tar.xz" "$release_dir/"
