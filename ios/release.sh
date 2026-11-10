#!/usr/bin/env bash
# Build and ship a TestFlight build from this Mac. No GitHub, no Xcode GUI.
#
# The CI workflow this replaces ran on a fresh runner every time, which minted a new
# development certificate per build and needed a pruning step to stay under Apple's
# cap. Building locally keeps one identity and skips all of that.
#
# Credentials: either works, and the script picks whichever is there.
#
#   a) The Xcode account. If you are signed in under Xcode > Settings > Accounts,
#      -allowProvisioningUpdates uses it, and nothing else is needed. This is how
#      this Mac is set up.
#
#   b) An App Store Connect API key, for a machine with no Xcode account:
#      App Store Connect > Users and Access > Integrations > App Store Connect API,
#      role "App Manager".
#        1. put the file at ~/private_keys/AuthKey_<KEYID>.p8   (chmod 600)
#        2. export ASC_KEY_ID=<KEYID> and ASC_ISSUER_ID=<UUID>, or write them to
#           ios/.asc-env, which is gitignored and sourced below.
#
# Then:  ./ios/release.sh
#
# Apple rejects a build made with a beta Xcode: "Unsupported SDK or Xcode version".
# The upload gets all the way through signing and transfer before it is refused, so
# the failure looks like a network problem and is not. Check `xcodebuild -version`:
# a build number ending in a lowercase letter (27A5237l) is a seed. Submitting needs
# a release Xcode or its latest RC.
#
# The build number is the current time as yymmddHHMM: always increasing, never
# collides, and readable — 2608291359 is 13:59 on 29 Aug 2026. Apple only requires
# that it rise, and this cannot fail to.
set -euo pipefail

cd "$(dirname "$0")"
[ -f .asc-env ] && . ./.asc-env

# Use the API key when it is fully configured; otherwise fall back to the Xcode
# account, which -allowProvisioningUpdates picks up on its own.
# An empty array is "unbound" to macOS's bash 3.2 under `set -u`, so every use below
# is written ${AUTH[@]+"${AUTH[@]}"}: nothing when empty, the words when not.
AUTH=()
KEY="${ASC_KEY_ID:+$HOME/private_keys/AuthKey_${ASC_KEY_ID}.p8}"
if [ -n "${ASC_KEY_ID:-}" ] && [ -n "${ASC_ISSUER_ID:-}" ] && [ -f "$KEY" ]; then
  AUTH=(-authenticationKeyPath "$KEY"
        -authenticationKeyID "$ASC_KEY_ID"
        -authenticationKeyIssuerID "$ASC_ISSUER_ID")
  echo "==> Authenticating with the App Store Connect API key"
else
  echo "==> No API key configured; using the signed-in Xcode account"
fi

XCODE_BUILD=$(xcodebuild -version | sed -n 2p)
case "$XCODE_BUILD" in
  *[0-9][a-z]) echo "!!  $XCODE_BUILD looks like a beta Xcode. Apple refuses those on" >&2
               echo "!!  upload, after the transfer finishes. Expect it to fail." >&2 ;;
esac

BUILD="${BUILD_NUMBER:-$(date +%y%m%d%H%M)}"
ARCHIVE="build/TheSharpEdge.xcarchive"
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"

echo "==> Testing before shipping"
xcodebuild test -project TheSharpEdge.xcodeproj -scheme TheSharpEdge \
  -destination 'platform=iOS Simulator,name=iPad Pro 13-inch (M5)' -quiet

echo "==> Archiving build $BUILD"
xcodebuild -project TheSharpEdge.xcodeproj -scheme TheSharpEdge \
  -configuration Release -destination 'generic/platform=iOS' \
  -archivePath "$ARCHIVE" CURRENT_PROJECT_VERSION="$BUILD" \
  -allowProvisioningUpdates ${AUTH[@]+"${AUTH[@]}"} \
  archive

echo "==> Uploading to TestFlight"
xcodebuild -exportArchive -archivePath "$ARCHIVE" \
  -exportOptionsPlist exportOptions.plist \
  -allowProvisioningUpdates ${AUTH[@]+"${AUTH[@]}"}

echo "==> Build $BUILD uploaded. Processing takes a few minutes before it appears in TestFlight."
