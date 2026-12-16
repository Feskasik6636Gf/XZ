#!/usr/bin/env bash
# usage: publish.sh <dest-subdir> <files...>  -> commits files to branch echo-kai-out
set -e
DEST="$1"; shift
W=$(mktemp -d)
git config --global user.name "github-actions[bot]"; git config --global user.email "41898282+github-actions[bot]@users.noreply.github.com"
URL="https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
for i in 1 2 3 4 5 6 7 8; do
  rm -rf "$W/r"
  if git clone -q --depth 1 -b echo-kai-out "$URL" "$W/r" 2>/dev/null; then :; else git init -q -b echo-kai-out "$W/r"; git -C "$W/r" remote add origin "$URL"; fi
  mkdir -p "$W/r/$DEST"; cp -r "$@" "$W/r/$DEST/" 2>/dev/null || true
  git -C "$W/r" add -A; git -C "$W/r" commit -qm "out: $DEST" || exit 0
  git -C "$W/r" push -q origin echo-kai-out && exit 0
  sleep $((RANDOM % 10 + 3))
done
exit 1
