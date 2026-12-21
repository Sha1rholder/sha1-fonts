#!/usr/bin/env bash
set -euo pipefail

release_number=${SHA1_RELEASE_NUMBER:?SHA1_RELEASE_NUMBER is required}
if [[ ! $release_number =~ ^[1-9][0-9]*$ ]]; then
	printf 'Invalid release number: %s\n' "$release_number" >&2
	exit 1
fi
tag="v${release_number}"
release_dir="Sha1/temp/release"
mkdir -p "$release_dir"
draft_exists=false

# 已发布的工作流编号保持不变，重跑仅补完草稿
if gh release view "$tag" --json isDraft --jq '.isDraft' >"$release_dir/is-draft.txt"; then
	draft_exists=true
	if [[ $(cat "$release_dir/is-draft.txt") == false ]]; then
		printf 'Release %s is already published\n' "$tag"
		exit 0
	fi
fi

bash .github/scripts/package.sh

# 只将没有正式发布记录视为首次发布；API请求失败必须终止
latest_tag=$(gh release list --exclude-drafts --exclude-pre-releases --limit 1 --json tagName --jq '.[0].tagName // empty')
if [[ -n $latest_tag ]]; then
	latest_tag=$(gh release view --json tagName --jq '.tagName')
	# 旧版缺少新格式的归档时，摘要列表不同，自动发布一次
	gh api "repos/$GH_REPO/releases/tags/$latest_tag" --jq '
		.assets | sort_by(.name)[] |
		select(.name == "Sha1-Complete.tar.xz" or .name == "Sha1-Nix.tar.xz" or .name == "Sha1-Patch.tar.xz") |
		(.digest // "" | ltrimstr("sha256:")) + "  " + .name
	' >"$release_dir/previous-hashes.txt"
	if cmp -s "$release_dir/SHA256SUMS" "$release_dir/previous-hashes.txt"; then
		printf 'Archives match release %s; skipping release\n' "$latest_tag"
		exit 0
	fi
fi

printf 'Version %s, built and verified from commit [%s](%s/%s/commit/%s).\n\nChoose one archive:\n- Sha1-Complete.tar.xz: standalone complete fonts.\n- Sha1-Patch.tar.xz: lightweight patches for use with the Noto font families.\n- Sha1-Nix.tar.xz: complete fonts with a Nix flake and Home Manager module.\n\nAll archives include the OFL license. The Complete and Patch archives also include a build manifest and verification report.\n\nSHA-256 checksums:\n\n```text\n' \
	"$release_number" "$GITHUB_SHA" "$GITHUB_SERVER_URL" "$GH_REPO" "$GITHUB_SHA" >"$release_dir/notes.md"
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

# 只有主分支当前提交可更新最新版，避免较慢的旧构建覆盖
latest=false
head_sha=$(gh api "repos/${GH_REPO}/commits/main" --jq '.sha')
if [[ $head_sha == "$GITHUB_SHA" ]]; then
	latest=true
fi
gh release edit "$tag" --notes-file "$release_dir/notes.md" --draft=false --latest="$latest"
