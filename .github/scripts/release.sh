#!/usr/bin/env bash
set -euo pipefail

read_version() {
	uv run --frozen python -c 'import sys, tomllib; print(tomllib.load(sys.stdin.buffer)["project"]["version"])'
}

version_at() {
	gh api "repos/$GH_REPO/contents/pyproject.toml?ref=$1" \
		-H 'Accept: application/vnd.github.raw+json' | read_version
}

phase=${1:?expected prepare or publish}
[[ $phase == prepare || $phase == publish ]] || exit 2
version=$(uv version --short)
# 自动发布比较整次推送的端点，手动运行可补发main当前版本
if [[ $phase == prepare && $GITHUB_EVENT_NAME == push ]]; then
	previous=$(version_at "${BEFORE_SHA:?BEFORE_SHA is required}")
	if [[ $version == "$previous" ]]; then
		printf 'Project version unchanged (%s), skipping release\n' "$version"
		exit 0
	fi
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

# 在耗时构建前创建标签。重跑只能复用同一提交，绝不移动已有标签
ref="refs/tags/$tag"
if [[ $phase == prepare ]]; then
	existing=$(gh api "repos/$GH_REPO/git/matching-refs/tags/$tag" --jq ".[] | select(.ref == \"$ref\") | .ref")
fi
if [[ $phase == prepare && -z $existing ]]; then
	gh api --method POST "repos/$GH_REPO/git/refs" -f ref="$ref" -f sha="$GITHUB_SHA" --silent
else
	# 解析到提交，兼容轻量标签和附注标签
	commit=$(gh api "repos/$GH_REPO/commits/$ref" --jq .sha)
	if [[ $commit != "$GITHUB_SHA" ]]; then
		printf 'Expected %s at %s, found %s. Refusing to publish.\n' "$ref" "$GITHUB_SHA" "$commit" >&2
		exit 1
	fi
fi

if [[ $phase == prepare ]]; then
	echo "publish=true" >> "$GITHUB_OUTPUT"
	exit 0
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
		--verify-tag --target "$GITHUB_SHA" \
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
