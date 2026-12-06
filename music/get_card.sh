#!/bin/bash
# Claude 세션용: cards 브랜치의 <회차>/ 파일을 /mnt/project-files/ai-playlist/episodes/<회차>/ 로 받기
EP=$1; D=/mnt/project-files/ai-playlist/episodes/$EP/; mkdir -p "$D"
R=repos/jacobhong082-cmd/playlist-agent; sha=$(gh api $R/branches/cards --jq .commit.sha)
for f in $(gh api "$R/contents/$EP?ref=$sha" --jq '.[].name'); do
  gh api "$R/contents/$EP/$f?ref=$sha" -H "Accept: application/vnd.github.raw" > "$D$f"; done
ls -la "$D"
