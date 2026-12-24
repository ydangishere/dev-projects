#!/usr/bin/env bash
# Build the static demo of both web apps into .local/demo-site/bookxere (see docs/demo.md).
# Requires the dependencies of both apps and packages/design-system/dist (see docs/development-setup.md).
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$PWD/.local/demo-site/bookxere"

rm -rf "$OUT"
mkdir -p "$OUT/demo"

(cd frontend && npx vite build --config vite.config.ts --mode demo --outDir "../.local/demo-build/frontend" --emptyOutDir) &
FRONTEND=$!
(cd admin && npx vite build --config vite.config.ts --mode demo --outDir "../.local/demo-build/admin" --emptyOutDir) &
ADMIN=$!
wait "$FRONTEND"
wait "$ADMIN"

cp -R .local/demo-build/frontend/. "$OUT/"
mkdir -p "$OUT/admin"
cp -R .local/demo-build/admin/. "$OUT/admin/"

# GitHub Pages has no rewrite rule: each route gets its own copy of index.html, served at /route
add_routes() {
  grep -oE "path: '[a-z][a-z-]*'" "$1/src/App.tsx" | cut -d"'" -f2 | while read -r route; do
    cp "$2/index.html" "$2/$route.html"
  done
}
add_routes frontend "$OUT"
add_routes admin "$OUT/admin"

# Pictures of the sample data
cp backend/scripts/img/*.jpg "$OUT/demo/"
cp frontend/src/assets/img/{mini,midi,maxi}.png "$OUT/demo/"
for letter in a b c; do
  cat > "$OUT/demo/supplier-$letter.svg" <<SVG
<svg xmlns="http://www.w3.org/2000/svg" width="60" height="30" viewBox="0 0 60 30"><rect width="60" height="30" rx="4" fill="#0D347D"/><text x="30" y="21" font-family="sans-serif" font-size="17" font-weight="700" text-anchor="middle" fill="#FFFFFF">${letter^^}</text></svg>
SVG
done

echo "Demo site: $OUT"
