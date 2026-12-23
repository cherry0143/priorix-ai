#!/bin/bash
# Run by the owner: copies the Google client ID and secret from .env into the linked Vercel project and creates the
# key that protects saved Gmail permissions there. Nothing is printed. An existing key is kept: a new one would end
# every Gmail connection and all two-step sign-ins of the website.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .vercel/project.json ] || { echo "Link the project first: npx vercel link"; exit 1; }
vercel() { npx --yes vercel@latest "$@"; }
for name in PRIORIX_GOOGLE_CLIENT_ID PRIORIX_GOOGLE_CLIENT_SECRET; do
  value=$(grep -E "^$name=" .env | head -1 | cut -d= -f2- | tr -d "\"' \r")
  [ -n "$value" ] || { echo "$name is empty in backend/.env"; exit 1; }
  vercel env rm "$name" production --yes >/dev/null 2>&1 || true
  printf %s "$value" | vercel env add "$name" production >/dev/null 2>&1 || { echo "$name could not be saved"; exit 1; }
done
saved=$(vercel env ls production 2>/dev/null) || { echo "Vercel could not be read. Run this again."; exit 1; }
if ! grep -q PRIORIX_TOKEN_KEY <<<"$saved"; then
  openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n' | vercel env add PRIORIX_TOKEN_KEY production >/dev/null 2>&1 || { echo "The key could not be saved"; exit 1; }
fi
echo "Done: Google sign-in is ready for the next deployment."
