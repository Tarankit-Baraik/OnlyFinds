#!/bin/sh
# Usage: scripts/check_commits.sh <rev-range>. Fails if any commit message in range has an AI co-author trailer.
set -eu
range="${1:?usage: check_commits.sh <rev-range>}"
git rev-list "$range" > /dev/null  # bad range must fail, not pass silently
if git log --format=%B "$range" | grep -iE '^co-authored-by:.*(claude|anthropic)'; then
  echo "check_commits: AI co-author trailer found in $range" >&2
  exit 1
fi
echo "check_commits: ok"
