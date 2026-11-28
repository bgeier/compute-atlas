#!/usr/bin/env bash
# Applies the atlas overlay (integrations/osiris) to vendor/osiris.
#  0. Resets vendor/osiris to its pinned commit: reverts edits to Osiris's own files and removes
#     untracked files under src/ (overlay files from an earlier version), so the result depends
#     only on this repo. Ignored files (node_modules, .next) are left alone.
#  1. Copies the overlay's own files (pages and API routes) into place, using the file map in
#     integrations/osiris/INSTALL.md.
#  2. Applies .devcontainer/osiris-overlay.patch: the edits to Osiris's own files.
set -euo pipefail

cd "$(dirname "$0")/.."
SRC=integrations/osiris
DST=vendor/osiris

git -C "$DST" checkout -q -- .
git -C "$DST" clean -fdq -- src

# Pages: <name>-page.tsx becomes /<name>, and <name>-layout.tsx its layout (server-side metadata
# such as the title). Any other top-level .tsx is a component.
for f in "$SRC"/*.tsx; do
  name="$(basename "$f")"
  case "$name" in
    *-page.tsx)
      mkdir -p "$DST/src/app/${name%-page.tsx}"
      cp "$f" "$DST/src/app/${name%-page.tsx}/page.tsx" ;;
    *-layout.tsx)
      mkdir -p "$DST/src/app/${name%-layout.tsx}"
      cp "$f" "$DST/src/app/${name%-layout.tsx}/layout.tsx" ;;
    *) cp "$f" "$DST/src/components/$name" ;;
  esac
done

# API routes: destination from INSTALL.md's table, else src/app/api/<name>/route.ts.
for f in "$SRC"/routes/*-route.ts; do
  name="$(basename "$f")"
  dest="$(grep -oE "^\| \`routes/$name\` \| \`[^\`]+\`" "$SRC/INSTALL.md" | sed -E 's/.*\| `([^`]+)`$/\1/' || true)"
  [ -n "$dest" ] || dest="src/app/api/${name%-route.ts}/route.ts"
  mkdir -p "$DST/$(dirname "$dest")"
  cp "$f" "$DST/$dest"
done

git -C "$DST" apply "$PWD/.devcontainer/osiris-overlay.patch"
echo "[overlay] done"
