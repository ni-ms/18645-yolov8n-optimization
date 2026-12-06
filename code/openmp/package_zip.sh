#!/bin/bash
# Build the Project 4 code hand-in: nmsharma_project4_code.zip.
# Packages committed code/ from HEAD (git archive) and places code/openmp/ZIP_README.md
# at the archive root as README.md. Run from the repository root:
#   bash code/openmp/package_zip.sh [output-dir]
# Uncommitted changes under code/ are NOT included; the script stops if there are any.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
outdir=$(cd "${1:-.}" && pwd)
name=nmsharma_project4_code
zipfile="$outdir/$name.zip"

if [ -n "$(git status --porcelain -- code/)" ]; then
  echo "Uncommitted changes under code/; commit them first:" >&2
  git status --short -- code/ >&2
  exit 1
fi

tmp=$(mktemp -d "${TMPDIR:-/tmp}/p4zip.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
git archive --format=tar --prefix="$name/" HEAD \
  code/README.md code/openmp code/optimized code/reference \
  code/.workspace/diagnostics/block_major_input_v1 | tar -x -C "$tmp"
git show HEAD:code/openmp/ZIP_README.md > "$tmp/$name/README.md"
git rev-parse HEAD > "$tmp/$name/COMMIT"

rm -f "$zipfile"
if command -v zip >/dev/null 2>&1; then
  (cd "$tmp" && zip -qry "$zipfile" "$name")   # -y keeps the code/optimized symlink
else
  # Fallback follows the symlink, storing code/optimized as a real folder.
  (cd "$tmp" && python3 -m zipfile -c "$zipfile" "$name")
fi
echo "Wrote $zipfile ($(git rev-parse --short HEAD))"
echo "Clean build test: unzip in an empty folder, cd $name, bash code/openmp/run_all_ece.sh"
