#!/usr/bin/env bash
# Publie l'interface et les données sur la branche `bot-data` (un seul commit, remplacé à chaque fois).
# Utilisé par GitHub Actions : GH_TOKEN et GITHUB_REPOSITORY sont requis.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
python3 "$root/scripts/export_dashboard.py" "$tmp/data.json"
if [ -n "${EXPORT_PATHS:-}" ]; then python3 "$root/scripts/export_paths.py" "$tmp/paths.json.gz"; fi
cp "$root/web/index.html" "$tmp/index.html"
touch "$tmp/.nojekyll"
cd "$tmp"
git init -q -b bot-data
git add -A
git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -q -m "Données du bot (simulation)"
auth="$(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)"
git -c http.extraheader="AUTHORIZATION: basic $auth" \
  push -q --force "https://github.com/${GITHUB_REPOSITORY}.git" bot-data
