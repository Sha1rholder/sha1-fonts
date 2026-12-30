#!/usr/bin/env bash
set -euo pipefail
shopt -s failglob

release_dir="$PWD/Sha1/temp/release"
mkdir -p "$release_dir"

stage=$(mktemp -d "$release_dir/package.XXXXXX")
trap 'rm -rf "$stage"' EXIT

# 固定归档顺序和元数据，便于按压缩包摘要判断是否需要发布
pack_archive() {
	tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner \
		-cJf "$release_dir/Sha1-$1.tar.xz" -C "$stage/$1" Sha1
}

for series in Complete Patch; do
	kind=$(printf '%s' "$series" | tr '[:upper:]' '[:lower:]')
	root="$stage/$series/Sha1"
	mkdir -p "$root/$kind"
	cp Sha1/"$kind"/*.ttf "$root/$kind/"
	cp Sha1/OFL.txt "$root/"
	jq --arg prefix "$kind/" \
		'.fonts |= map(select(.file | startswith($prefix)))' \
		Sha1/manifest.json >"$root/manifest.json"
	if [[ $kind == complete ]]; then
		jq 'del(.fonts, .latin_styles)' Sha1/verification.json >"$root/verification.json"
	else
		jq 'del(.complete_fonts)' Sha1/verification.json >"$root/verification.json"
	fi
	pack_archive "$series"
done

install -Dm644 flake.nix flake.lock Sha1/OFL.txt -t "$stage/Nix/Sha1"
install -Dm644 Sha1/complete/*.ttf -t "$stage/Nix/Sha1/fonts"
pack_archive Nix

(
	cd "$release_dir"
	sha256sum Sha1-{Complete,Nix,Patch}.tar.xz >SHA256SUMS
)
