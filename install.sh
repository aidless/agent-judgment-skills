#!/usr/bin/env bash
# Install all bundled judgment skills into a target skills directory.
# Idempotent: re-running leaves the same bytes; unchanged files are not rewritten.
# Usage: ./install.sh [--target DIR] [--dry-run]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SCRIPT_DIR/skills"
TARGET="${HOME}/.claude/skills"
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: install.sh [--target DIR] [--dry-run]

  --target DIR   install destination (default: ~/.claude/skills)
  --dry-run      print what would be copied; write nothing
  -h, --help     show this help
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --target)
      [ "$#" -ge 2 ] || { echo "ERROR: --target needs a directory" >&2; exit 2; }
      TARGET="$2"; shift 2 ;;
    --target=*)
      TARGET="${1#*=}"; shift ;;
    --dry-run)
      DRY_RUN=1; shift ;;
    -h|--help)
      usage; exit 0 ;;
    *)
      echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ ! -d "$SRC" ]; then
  echo "ERROR: bundled skills directory missing: $SRC" >&2
  exit 1
fi

# Expand a leading ~ in the user-supplied target.
case "$TARGET" in
  '~') TARGET="$HOME" ;;
  '~/'*) TARGET="$HOME/${TARGET#\~/}" ;;
esac

installed=0
updated=0
skipped=0
while IFS= read -r srcdir; do
  [ -f "$srcdir/SKILL.md" ] || continue
  name="$(basename "$srcdir")"
  destdir="$TARGET/$name"

  mapfile -t rels < <(cd "$srcdir" && find . -type f -print | sed 's#^\./##' | sort)

  if [ "$DRY_RUN" -eq 1 ]; then
    printf 'DRY-RUN: %-46s -> %s (%d files)\n' "$name" "$destdir" "${#rels[@]}"
    installed=$((installed + 1))
    continue
  fi

  mkdir -p "$destdir"
  for rel in "${rels[@]}"; do
    dst="$destdir/$rel"
    if [ -f "$dst" ] && cmp -s "$srcdir/$rel" "$dst"; then
      skipped=$((skipped + 1))
      continue
    fi
    mkdir -p "$(dirname "$dst")"
    cp -aL "$srcdir/$rel" "$dst"
    updated=$((updated + 1))
  done
  if [ ! -f "$destdir/SKILL.md" ]; then
    echo "ERROR: install verification failed for $name" >&2
    exit 1
  fi
  printf 'INSTALLED: %-46s -> %s\n' "$name" "$destdir"
  installed=$((installed + 1))
done < <(find "$SRC" -mindepth 1 -maxdepth 1 -type d | sort)

if [ "$DRY_RUN" -eq 1 ]; then
  printf 'DRY-RUN complete: %d skills would be installed to %s (nothing written)\n' "$installed" "$TARGET"
else
  printf 'Complete: %d skills installed to %s (%d files copied, %d already current)\n' \
    "$installed" "$TARGET" "$updated" "$skipped"
fi
