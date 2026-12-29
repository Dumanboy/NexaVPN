# Build and test plan

## Phase 0 — source integrity

- Run `scripts/bootstrap-sources.sh`.
- Verify both checked-out commit hashes match `sources.lock.json`.
- Run Git LFS pull for MLM and confirm native files are real binaries, not LFS pointer text.
- Preserve upstream `LICENSE`, `ADDITIONAL-TERMS.md`, third-party licenses and notices.

## Phase 1 — baseline builds

Build each upstream Android application independently before changing anything:

```bash
cd upstream/mlmvpn_android
./gradlew :app:assembleDebug
./gradlew :app:testDebugUnitTest

cd ../Bridge-Android
./gradlew :app:assembleDebug
./gradlew :app:testDebugUnitTest
```

Save both baseline build logs and APK hashes.

## Phase 2 — compatibility audit

- Compare Gradle wrapper, Android Gradle Plugin, Kotlin, Compose BOM, targetSdk and native toolchains.
- Compare application manifests and permissions.
- Compare `VpnService` declarations and lifecycle.
- Inventory all `.aar`, `.so`, `.dat`, `.jar` and ABI variants.
- Compare storage/preferences schemas and subscription formats.

Do not upgrade the whole MLM build toolchain just to match Bridge. Make the smallest tested dependency changes; the MLM Telegram/Gereh build logic may impose constraints.

## Phase 3 — feature integration

Port one feature at a time behind an adapter. For each feature:
- Add unit tests for parsing and state transitions.
- Add a fake-engine test for start/stop and failure recovery.
- Add device tests for Android 7–current supported API levels.
- Check battery, network changes, process death, background restrictions and notification behavior.
- Confirm the existing MLM service remains the only TUN owner.

## Phase 4 — release gates

- Debug and release builds pass.
- No unresolved duplicate classes or native library collisions.
- No hardcoded credentials, private endpoints or signing secrets.
- Permissions are minimal and explained.
- The About screen and release metadata carry the required upstream credits.
- Install / update / rollback tested on arm64 and armeabi-v7a.
- A real VPN connection is manually verified on a device; a successful Gradle build alone is not evidence that the tunnel works.
