#!/bin/bash
# Log in to Meitav once, then pull the data straight away (the session dies in ~30 min).
# Read-only: only alpha-engine's fetch scripts run after the login.
set -uo pipefail
umask 077
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"

REPO="$(cd "$(dirname "$0")/.." && pwd)"
ENGINE="${ALPHA_ENGINE_DIR:-$HOME/dev/alpha-engine}"
PY="${MEITAV_PYTHON:-$HOME/dev/meitav-mcp/.venv/bin/python}"
AUTH="$ENGINE/.infisical-auth"
DOMAIN="https://app.infisical.com"
PROJECT="$(/usr/bin/plutil -extract workspaceId raw "$ENGINE/.infisical.json" 2>/dev/null)"
LOCK="$HOME/.meitav/unattended.lock"

say() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
fail() {
  say "FAILED: $1"
  [ -n "${MEITAV_NO_NOTIFY:-}" ] || /usr/bin/osascript -e 'on run a' \
    -e 'display notification (item 1 of a) with title "Meitav refresh stopped"' -e 'end run' "$1" >/dev/null 2>&1
  exit 1
}

mkdir -p "$HOME/.meitav"
[ -t 1 ] || exec >>"$HOME/.meitav/unattended.log" 2>&1   # `open` drops launchd's output paths
mkdir "$LOCK" 2>/dev/null || fail "another run is active, or remove $LOCK"
trap 'rmdir "$LOCK"' EXIT

curl -s -o /dev/null --max-time 10 "$DOMAIN" || fail "no network"
[ -s "$AUTH" ] || fail "missing $AUTH"
[ -n "$PROJECT" ] || fail "no Infisical project id in $ENGINE/.infisical.json"
TOKEN="$( . "$AUTH"
  INFISICAL_UNIVERSAL_AUTH_CLIENT_ID="$CLIENT_ID" INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET="$CLIENT_SECRET" \
    infisical login --method=universal-auth --domain="$DOMAIN" --silent --plain 2>/dev/null )"
[ -n "$TOKEN" ] || fail "Infisical login failed"

# --path /meitav: only this process gets the ID; other alpha-engine jobs read the root path.
INFISICAL_TOKEN="$TOKEN" infisical run --silent --domain="$DOMAIN" --projectId="$PROJECT" --env=prod --path=/meitav -- \
  env -u INFISICAL_TOKEN "$PY" "$REPO/scripts/unattended_login.py"
rc=$?
unset TOKEN
[ "$rc" -eq 0 ] || fail "login did not complete (code $rc), see the log"

cd "$ENGINE" || fail "missing $ENGINE"
bad=""
for step in fetch-portfolio fetch-transactions fetch-performance; do
  say "$step"
  npx tsx "scripts/$step.ts" || bad="$bad $step"
done
[ -z "$bad" ] || fail "logged in, but failed:$bad"
say "OK: login and all three pulls succeeded"
