#!/usr/bin/env bash
# Commit new content and start a deploy. Pushes made with the built-in GitHub token
# don't trigger other workflows, so the deploy has to be started explicitly.
set -euo pipefail
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add src/content data
if git diff --cached --quiet; then echo "Nothing to publish."; exit 0; fi
git commit -qm "$1"
for attempt in 1 2 3 4 5; do
  if git push -q origin "HEAD:$GITHUB_REF_NAME"; then
    gh workflow run deploy.yml --ref "$GITHUB_REF_NAME"
    exit 0
  fi
  sleep $((attempt * 2))
  git pull -q --rebase origin "$GITHUB_REF_NAME"
done
echo "Could not push after 5 attempts." >&2
exit 1
