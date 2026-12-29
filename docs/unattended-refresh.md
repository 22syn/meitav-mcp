# Unattended weekly refresh

Logs in once and immediately runs alpha-engine's three read-only fetch scripts.

1. Store `MEITAV_ID_NUMBER` and `MEITAV_PHONE` in Infisical: alpha-engine project, `prod`, folder `/meitav`.
2. Run `scripts/install-unattended.sh` from the main checkout, and grant the app Full Disk Access.
3. First run: `open ~/Applications/Meitav\ Refresh.app`. Log: `~/.meitav/unattended.log`.

- A failed login creates `~/.meitav/unattended-blocked`; nothing runs again until the owner deletes it.
- A preflight failure (no secrets, no Messages access, no network) submits nothing and does not block.
- The Mac must be awake and logged in: the site resets headless browsers.
- The ID and the SMS code are both reachable from this Mac. Whoever controls it can open the account.
- Turn off: `launchctl bootout gui/$(id -u)/com.xsheva.meitav-refresh` and delete the plist from `~/Library/LaunchAgents`.
