# The Sharp Edge — iPad app

A native SwiftUI iPadOS app for The Sharp Edge. It talks to the existing FastAPI
backend over Tailscale — browse, kitchen-sane scaling, cook mode, editing,
Library search, and streaming Ask/RAG. This laptop is only the build machine; the
shipped app has zero dependency on it.

## Requirements
- Xcode 16+ (built/tested with 16.4, iOS 18.5 SDK)
- iPadOS 17.0+ target
- For real data: the iPad on the **home Tailscale network** with the backend stack running.

## Open & run (simulator)
```bash
open "ios/TheSharpEdge.xcodeproj"
# Scheme: TheSharpEdge · Destination: any iPad simulator · ⌘R
```

Headless build + run:
```bash
DEV=/Applications/Xcode.app/Contents/Developer
DEVELOPER_DIR=$DEV xcodebuild -project ios/TheSharpEdge.xcodeproj -scheme TheSharpEdge \
  -destination 'platform=iOS Simulator,name=iPad Pro 11-inch (M4)' \
  -derivedDataPath ios/build CODE_SIGNING_ALLOWED=NO build
DEVELOPER_DIR=$DEV xcrun simctl install booted ios/build/Build/Products/Debug-iphonesimulator/TheSharpEdge.app
DEVELOPER_DIR=$DEV xcrun simctl launch booted com.sharpedge.TheSharpEdge
```

> Note: `xcode-select` on this machine points at CommandLineTools, so prefix
> `xcodebuild`/`simctl` with `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer`
> (or run `sudo xcode-select -s /Applications/Xcode.app`).

### Sample data
In DEBUG the app defaults to **sample data** (bundled fixtures) so every screen works
without the backend. Toggle it in **Settings → Developer → Use sample data**, or set the
launch env var `SIMCTL_CHILD_UITEST_ROUTE=<slug|library|ask|gluten|settings>` to open a
screen directly for screenshots.

## Point at the real backend
1. Ensure the iPad has **Tailscale** active and the FastAPI stack is running.
2. In the app: **Settings**
   - **Base URL**: `http://100.110.190.10:8010` (the default; compose publishes the API on host port 8010)
   - **API token**: the deployment's `API_TOKEN` (only needed to save recipe edits). Reads, scaling, Ask and Library search need no token.
   - Turn **off** "Use sample data".
   - Tap **Test connection** — expect "API ok" (or "API + index ok" when Atlas/RAG is reachable).

The token is stored in the **Keychain**; the base URL and GF filter in UserDefaults.
Ask streams over SSE; Library search and Ask require the Atlas stack (they degrade
gracefully — "index unreachable" — when it's down).

## TestFlight
1. **Signing**: select the target → **Signing & Capabilities** → check *Automatically manage
   signing* → pick your **Team**. (Team ID can't be committed, so this is the one manual step.)
2. Optionally change the **bundle identifier** (`com.sharpedge.TheSharpEdge`) to one in your
   developer account before the first upload. Bump `MARKETING_VERSION` / build number per release.
3. **Product → Archive**, then **Distribute App → TestFlight & App Store Connect**.
4. **App Transport Security**: the app ships with `NSAllowsArbitraryLoads` because the backend
   is plain HTTP over the private tailnet. That's intentional for this self-hosted app; if App
   Review asks, the justification is "connects only to a user-configured server on the user's
   own private network."
5. **Local network**: `NSLocalNetworkUsageDescription` is set — iOS will prompt on first
   connect to a Tailscale `100.x` host.

## Fonts
Ships on system fallbacks (serif display, monospaced quantities) so it builds with no
bundled fonts. To use the real faces, drop `Fraunces`, `Work Sans` and `Spline Sans Mono`
`.ttf`s into `TheSharpEdge/` — `FontRegistrar` registers them at launch automatically (the
synchronized project group picks them up with no pbxproj edit).

## Layout
```
ios/TheSharpEdge/
  App/            App entry, NavigationSplitView shell, environment
  Config/         AppConfig (URL/token/flags), Keychain
  Models/         Codable mirrors of the API schemas
  Networking/     APIClient, SSEClient, Endpoints, JSON coding, DataSource, errors
  Domain/         ScalingEngine (server-parity), StepText, Grouping
  DesignSystem/   Theme tokens, Typography, Components
  Features/       Home, Recipe, Cook, Library, Ask, Editor, Settings, Reference
  Support/        SampleData + SampleDataSource
  Info.plist      ATS + local-network + scene keys
```

The scaling math in `Domain/ScalingEngine.swift` is a verbatim port of
`api/app/services/scaling.py` and is verified against the server's `test_scaling.py`
table (44 checks) — the server's `/recipes/{slug}/scale` remains canonical for
shopping-list/card export.

## Shipping a build

The app is one universal binary: `UIDeviceFamily` is `[1, 2]`, so the same build is the
iOS app and the iPadOS app. It embeds two more bundles — `TheSharpEdgeWidgets.appex`
(the home-screen widget and the cook-timer Live Activity) and `TheSharpEdgeWatch.app`.

```bash
./ios/release.sh          # test, archive, upload to TestFlight
```

Credentials are already in place on this Mac: Xcode is signed in, and
`-allowProvisioningUpdates` uses that account. No App Store Connect API key is
needed here. The script still accepts one — `~/private_keys/AuthKey_<KEYID>.p8`
plus its two ids in the gitignored `ios/.asc-env` — for a machine with no Xcode
account, and picks whichever it finds.

The one-time provisioning that `DECISIONS.md` anticipated is **done**: the App
Group `group.com.blanke.thesharpedge` is registered, and Store profiles now exist
for `com.blanke.thesharpedge` and `.widgets` carrying it.

### Xcode must not be a beta

Apple refuses a build made with a seed SDK:

> Unsupported SDK or Xcode version. Your app was built with an SDK or version of
> Xcode that isn't supported.

The refusal arrives *server side, after the upload completes*, so it reads as a
transfer problem and is not. `xcodebuild -version` tells you which you have: the
App Store release is `27A266a`, a seed looks like `27A5237l` — a long number
before the trailing letter. `release.sh` checks this and warns before spending
the upload.

This bit once, on 2026-09-18. The fix was `mas install 497799835` (the App Store
Xcode); the seed was kept at `/Applications/Xcode-beta.app` rather than replaced.
After switching Xcode versions, `simctl` may refuse to start with a
`CoreSimulator version change` error — `killall -9
com.apple.CoreSimulator.CoreSimulatorService` clears the stale one.

### Verifying without uploading

Everything up to signing can be checked on any Mac with Xcode:

```bash
# the whole suite on a simulator (fixtures resolve via #filePath, so simulator only)
DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer xcodebuild test \
  -project ios/TheSharpEdge.xcodeproj -scheme TheSharpEdge \
  -destination 'platform=iOS Simulator,name=iPad Pro 11-inch (M5)'

# a real device Release build, unsigned
DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer xcodebuild \
  -project ios/TheSharpEdge.xcodeproj -scheme TheSharpEdge \
  -destination 'generic/platform=iOS' -configuration Release \
  build CODE_SIGNING_ALLOWED=NO

# an unsigned archive, to inspect what would ship
DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer xcodebuild \
  -project ios/TheSharpEdge.xcodeproj -scheme TheSharpEdge \
  -configuration Release -destination 'generic/platform=iOS' \
  -archivePath ios/build/TheSharpEdge.xcarchive \
  CURRENT_PROJECT_VERSION=$(date +%y%m%d%H%M) CODE_SIGNING_ALLOWED=NO archive
```

Three things a simulator cannot prove and a TestFlight build on real hardware can: the
Live Activity actually rendering on a lock screen and in the Dynamic Island, Siri
matching the shortcut phrases, and Handoff crossing between two devices. All three are
covered by unit tests up to the system boundary.

