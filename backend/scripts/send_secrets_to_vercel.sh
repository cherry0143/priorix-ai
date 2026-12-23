#!/bin/bash
# Run once by the owner: copies the database address from .env.online into the linked Vercel project and creates
# the secret for the nightly reset. Nothing is printed. Port 6543 is Supabase's pooler for servers started on demand.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .vercel/project.json ] || { echo "Link the project first: npx vercel link"; exit 1; }
address=$(grep -E '^PRIORIX_DATABASE_URL=postgres' .env.online | head -1 | cut -d= -f2-)
[ -n "$address" ] || { echo ".env.online has no database address"; exit 1; }
case "$address" in *pooler.supabase.com:5432/*) address="${address/pooler.supabase.com:5432/pooler.supabase.com:6543}";; esac
for name in PRIORIX_DATABASE_URL CRON_SECRET; do npx --yes vercel@latest env rm "$name" production --yes >/dev/null 2>&1 || true; done
printf %s "$address" | npx --yes vercel@latest env add PRIORIX_DATABASE_URL production >/dev/null 2>&1
openssl rand -hex 24 | tr -d '\n' | npx --yes vercel@latest env add CRON_SECRET production >/dev/null 2>&1
echo "Done: both secrets are in Vercel."
echo "Last question: answer y, so that GitHub pushes no longer start builds of this backend."
npx --yes vercel@latest git disconnect || true
