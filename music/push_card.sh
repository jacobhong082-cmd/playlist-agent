#!/bin/bash
# 승인 카드 재료(미리보기·썸네일·장면·설명)를 'cards' 브랜치 <회차>/ 에 저장 → Claude가 받아서 Claude 앱에도 보여 줌.
# 사용: bash music/push_card.sh <영상 폴더> <회차>
set -e
SRC=$1; EP=$2; T=$(mktemp -d)
git config user.name "playlist-bot"; git config user.email "actions@users.noreply.github.com"
git clone -q --depth 1 --branch cards "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "$T" 2>/dev/null || {
  git init -q "$T"; git -C "$T" checkout -q -b cards; git -C "$T" remote add origin "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"; }
mkdir -p "$T/$EP"
for f in thumb.jpg scenes.jpg preview.mp4 description.txt meta.json; do [ -f "$SRC/$f" ] && cp "$SRC/$f" "$T/$EP/"; done
cd "$T" && git -c user.name=playlist-bot -c user.email=actions@users.noreply.github.com add "$EP" \
  && git -c user.name=playlist-bot -c user.email=actions@users.noreply.github.com commit -qm "card: $EP" && git push -q origin cards
echo "card pushed: $EP"
