#!/bin/bash
# Run by the owner. Builds a tiny app and schedules it weekly.
# Why an app: reading the SMS code needs Full Disk Access. Granting it to this one app
# avoids granting it to /bin/bash, which would cover every scheduled script on the Mac.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
APP="${MEITAV_APP:-$HOME/Applications/Meitav Refresh.app}"
LABEL="com.xsheva.meitav-refresh"
mkdir -p "$(dirname "$APP")"
if [ -d "$APP" ]; then
  echo "App already exists, kept (rebuilding would drop its Full Disk Access)"
else
  osacompile -o "$APP" -e "do shell script \"/bin/bash \" & quoted form of \"$REPO/scripts/unattended-refresh.sh\" & \"; true\""
fi
[ -n "${MEITAV_BUILD_ONLY:-}" ] && exit 0
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
cp "$REPO/scripts/$LABEL.plist" "$PLIST"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
open "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"
echo "Scheduled for Sundays 16:05. Now add this app under Full Disk Access: $APP"
