#!/usr/bin/env bash
# Download GLANCE-100K release assets into data/ and verify checksums.
#
# Requires the GitHub CLI (https://cli.github.com/). Run from the repo root:
#   bash scripts/download_data.sh [owner/repo]
set -euo pipefail

REPO="${1:-}"
if [ -z "$REPO" ]; then
  # infer from the git remote
  REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null || true)
fi
if [ -z "$REPO" ]; then
  echo "usage: bash scripts/download_data.sh <owner/repo>" >&2
  exit 1
fi

mkdir -p data
gh release download --repo "$REPO" --pattern '*' --dir data --clobber

cd data
sha256sum -c SHA256SUMS.txt
python ../scripts/reassemble_embeddings.py --data .
echo "download + verification complete -> data/"
