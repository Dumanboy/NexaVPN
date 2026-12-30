# Based on Bridge by m4hdisa: https://github.com/m4hdisa/Bridge-Android

# NexaVPN no-messenger Android build patch

This NexaVPN build is modified from Bridge and MLM VPN; it is not the official Bridge app. Bridge is not claimed as original NexaVPN work.

This patch prepares the `integration/full-source-merge` GitHub Actions workflow to build a single Android APK with MLM VPN and Bridge while excluding the embedded MLM CHAT / Telegram / Media3 messenger, its Rust chat core, Messenger widgets/services, and Messenger JNI libraries.

It also adds bounded retries to the Appteka legacy-native-bundle downloads. The previous observed Actions run failed at that network download step before Gradle started.

The patch is pinned to the current NexaVPN workflow and the MLM Android source snapshot inspected on 2026-12-29. The source-strip script is intentionally strict and aborts if its pinned source anchors drift or Messenger references remain. It does not delete VPN engines or Bridge native libraries.

Apply in Termux with `bash apply-nexavpn-no-messenger.sh`. The script resolves the existing workflow conflict using the updated upstream version, preserves both conflict sides as local backups, keeps the Git stash, validates the patch, commits only the five relevant files, and pushes the `integration/full-source-merge` branch.

The Android app's update checker points to `Dumanboy/NexaVPN`, not the upstream MLM app. The initial integrated app version and release tag are `1.0.0` / `v1.0.0`; later releases must increment the Android version and matching GitHub tag together.

The ZIP is a source/workflow patch, not an APK. GitHub Actions must complete successfully before `NexaVPN-universal-release.apk` is available in the `NexaVPN-APK-and-complete-source` artifact. A GitHub Release is published only when release-signing secrets are configured and security checks pass.

## Android APK scope

The current Android APK intentionally excludes the embedded MLM CHAT / Telegram / Media3 messenger, its Rust chat core, Messenger-only widgets, services and native libraries. The MLM VPN app, its VPN engines and the integrated Bridge Mode remain included. Messenger, iOS, desktop and web builds are deferred to a later phase.

The current APK version is `1.0.1` (versionCode `83`). The app minimum is Android 7.0 / API 24; Aether Free WARP remains Android 10 / API 29+. The updater checks releases in this NexaVPN repository; when a future app version is prepared, increment the Android version and update the release tag in the workflow together.
