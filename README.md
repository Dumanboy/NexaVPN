# NexaVPN — combined Android VPN

NexaVPN is being assembled from two pinned Android source projects into **one Android application and one universal APK**:

- MLM VPN Android: https://github.com/mlmvpn/mlmvpn_android
- Bridge Android: https://github.com/m4hdisa/Bridge-Android

**Based on Bridge by m4hdisa: https://github.com/m4hdisa/Bridge-Android**

The MLM VPN app is the base package. Bridge is included as an in-app **Bridge Mode** destination. The integration uses a VPN handoff coordinator so both engines do not intentionally hold Android's VPN/TUN slot at the same time. Android's standard user VPN-consent dialog remains required.

## Build

The full build is automated by `.github/workflows/build-nexavpn.yml` on pushes to `integration/**` branches or by manual workflow dispatch. The workflow pins both upstream commits, obtains and hash-checks the native components needed by the two projects, runs unit tests, builds a universal release APK, verifies its APK signature, and publishes the APK plus the combined source archive as a GitHub Release.

To reproduce the integration locally after obtaining the pinned source trees and staged binaries:

```bash
bash scripts/nexavpn/repackage-gomobile-aar.sh path/to/libbox.aar bg
bash scripts/nexavpn/repackage-gomobile-aar.sh path/to/psiphontunnel.aar pg
bash scripts/integrate-nexavpn-sources.sh path/to/mlmvpn_android path/to/Bridge-Android build/NexaVPN
```

Then use the Android SDK/NDK and Java toolchain documented in the workflow to run the Gradle tests and assemble the release build.

## Important provenance note

The pinned MLM VPN source repository does not contain every prebuilt native engine binary required by its existing Android app. The workflow currently restores a legacy MLM 1.2.45 native bundle from an external mirror and accepts it only when two fixed SHA-256 values match. The mirror's APK signing identity is not independently verified. Therefore the source and build procedure are documented, but this is **not yet a fully source-reproducible build**. See `NEXAVPN-MODIFICATIONS.md` in the generated source archive for details.

## Ownership and security

The NexaVPN repository owner controls the source, GitHub Actions workflow, release publication and signing configuration. Runtime VPN activation still requires Android's explicit VPN permission. No embedded master password, private signing key, hidden privilege escalation, or bypass of Android's consent screen is part of the app.

## Licences and attribution

The combined work is GPL-derived. Keep the upstream GPL notices and Bridge's additional attribution terms. The final source archive includes both upstream source trees and their licence notices. See `legal/NOTICE.md`.
