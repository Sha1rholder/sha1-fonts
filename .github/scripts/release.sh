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
release_dir="sha1-fonts/temp/release"
mkdir -p "$release_dir"
draft_exists=false

# 已发布的版本保持不变，仅允许同一提交重跑补完草稿
if release=$(gh release view "$tag" --json isDraft,targetCommitish 2>"$release_dir/release-view.err"); then
	if [[ $(jq -r '.isDraft' <<<"$release") == false ]]; then
		printf 'Release %s is already published\n' "$tag"
		exit 0
	fi
	if [[ $(jq -r '.targetCommitish' <<<"$release") != "$GITHUB_SHA" ]]; then
		printf 'Draft %s belongs to a different commit\n' "$tag" >&2
		exit 1
	fi
	draft_exists=true
elif ! grep -qi "release not found" "$release_dir/release-view.err"; then
	cat "$release_dir/release-view.err" >&2
	exit 1
fi

bash .github/scripts/package.sh
nix build --no-link -f .github/scripts/test-release.nix

(
	cd "$release_dir"
	printf 'Version %s, built and verified from commit [%s](%s/%s/commit/%s).\n\n' \
		"$version" "$GITHUB_SHA" "$GITHUB_SERVER_URL" "$GH_REPO" "$GITHUB_SHA"
	cat <<'EOF'
Download `sha1-fonts.tar.xz` and extract it.

- Install the OTF fonts in `sha1-fonts/`. No additional Noto fonts are required.
- Use the archive as a flake input and import `nixosModules.default` to install prebuilt fonts on NixOS.

The archive includes the OFL license, build manifest and verification report.

SHA-256

```text
EOF
	sha256sum sha1-fonts.tar.xz
	printf '```\n'
) >"$release_dir/notes.md"

if [[ $draft_exists == false ]]; then
	gh release create "$tag" \
		--target "$GITHUB_SHA" \
		--title "Sha1 fonts $tag" \
		--notes-file "$release_dir/notes.md" \
		--draft
fi

gh release upload "$tag" "$release_dir/sha1-fonts.tar.xz" --clobber

# 构建期间即使有后续推送，只要main仍使用该版本，就将它设为最新版
latest=false
main_version=$(version_at main)
if [[ $main_version == "$version" ]]; then
	latest=true
fi
gh release edit "$tag" --notes-file "$release_dir/notes.md" --draft=false --latest="$latest"
