#!/usr/bin/env bash
# Adds only this run's new report folders on top of the newest main, then rebuilds the lists. Retries if another run saves first.
set -euo pipefail
git config user.name "trading-ai"; git config user.email "actions@users.noreply.github.com"
new=$(mktemp -d); git ls-files --others --exclude-standard -z docs/runs | xargs -0 -r cp --parents -t "$new"
[ -d "$new/docs/runs" ] || { echo "No report was made"; exit 1; }
for try in 1 2 3 4 5 6 7 8; do
  git fetch -q origin main; git reset -q --hard origin/main; git clean -qfd docs
  cp -r "$new/docs/runs/." docs/runs/; python -m tai.index
  git add docs; git commit -qm "Add report: $(date -u +%F)"
  if git push -q origin HEAD:main; then exit 0; fi
  sleep $((try * 2 + RANDOM % 5))
done
echo "Could not save after 8 tries"; exit 1
