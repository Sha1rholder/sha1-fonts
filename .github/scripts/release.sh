#!/usr/bin/env bash
set -euo pipefail

read_version() {
	uv run --frozen python -c 'import sys, tomllib; print(tomllib.load(sys.stdin.buffer)["project"]["version"])'
}

version_at() {
	gh api "repos/$GH_REPO/contents/pyproject.toml?ref=$1" \
		-H 'Accept: application/vnd.github.raw+json' | read_version
}

# 比较整次推送的两个端点，包含一次推送多个提交的情况
version=$(read_version <pyproject.toml)
previous=$(version_at "${BEFORE_SHA:?BEFORE_SHA is required}")
if [[ $version == "$previous" ]]; then
	printf 'Project version unchanged (%s), skipping release\n' "$version"
	exit 0
fi

tag="v$version"
git check-ref-format "refs/tags/$tag"
release_dir="Sha1/temp/release"
draft_exists=false

# 已发布的版本保持不变，仅允许同一提交重跑补完草稿
if release=$(gh release view "$tag" --json isDraft,targetCommitish); then
	if [[ $(jq -r '.isDraft' <<<"$release") == false ]]; then
		printf 'Release %s is already published\n' "$tag"
		exit 0
	fi
	if [[ $(jq -r '.targetCommitish' <<<"$release") != "$GITHUB_SHA" ]]; then
		printf 'Draft %s belongs to a different commit\n' "$tag" >&2
		exit 1
	fi
	draft_exists=true
fi

bash .github/scripts/package.sh

printf 'Version %s, built and verified from commit [%s](%s/%s/commit/%s).\n\nChoose one archive:\n- Sha1-Complete.tar.xz: standalone complete fonts.\n- Sha1-Patch.tar.xz: lightweight patches for use with the Noto font families.\n- Sha1-Nix.tar.xz: complete fonts with a Nix flake and Home Manager module.\n\nAll archives include the OFL license. The Complete and Patch archives also include a build manifest and verification report.\n\nSHA-256 checksums:\n\n```text\n' \
	"$version" "$GITHUB_SHA" "$GITHUB_SERVER_URL" "$GH_REPO" "$GITHUB_SHA" >"$release_dir/notes.md"
cat "$release_dir/SHA256SUMS" >>"$release_dir/notes.md"
printf '```\n' >>"$release_dir/notes.md"

if [[ $draft_exists == false ]]; then
	gh release create "$tag" \
		--target "$GITHUB_SHA" \
		--title "Sha1 fonts $tag" \
		--notes-file "$release_dir/notes.md" \
		--draft
fi

gh release upload "$tag" "$release_dir/Sha1-Complete.tar.xz" "$release_dir/Sha1-Patch.tar.xz" "$release_dir/Sha1-Nix.tar.xz" --clobber

# 构建期间即使有后续推送，只要main仍使用该版本，就将它设为最新版
latest=false
main_version=$(version_at main)
if [[ $main_version == "$version" ]]; then
	latest=true
fi
gh release edit "$tag" --notes-file "$release_dir/notes.md" --draft=false --latest="$latest"
