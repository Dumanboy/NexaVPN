# NexaVPN — Android integration starter

> **Status:** integration scaffold only. This ZIP is not the complete merged application and does not contain a release APK.

The intended product combines the Android codebase of `mlmvpn/mlmvpn_android` with selected features from the Android companion repository `m4hdisa/Bridge-Android`. `m4hdisa/Bridge-app` is the desktop companion; its own README points Android users to the separate Bridge-Android repository.

Proposed product identity:
- Name: **NexaVPN**
- Application ID proposal: `app.nexavpn.android`
- New icon and visual identity; it is not an official release of either upstream project.

## Upstream sources

- MLM Android base: `mlmvpn/mlmvpn_android`, pinned to `fa64b25dd61237a3f6738f1494deb20cf756eee7` (Gradle versionName observed: `1.2.45`).
- Bridge Android implementation: `m4hdisa/Bridge-Android`, tag `v0.7.0`, commit `ff5f763169dd8e40029d47a37e4661fd29d884f4`.
- Bridge desktop companion: `m4hdisa/Bridge-app` (reference only; not an Android app module).

## What is included

- A feature overlap matrix and a safe integration design.
- Pinned source references.
- A bootstrap script that checks out both Android source repositories.
- A small Kotlin contract defining how future engine adapters should be registered without introducing a second VPN service.

The full upstream source trees are intentionally not embedded in this starter ZIP. The current GitHub connection exposed read-only access to the upstream repositories; it did not provide permission to create/push a new repository. The large MLM source also uses Git LFS for native libraries and data assets.

## Bootstrap

Requirements: Git, Git LFS, JDK 17, Android SDK, and sufficient disk space.

```bash
bash scripts/bootstrap-sources.sh
```

See `architecture/` and `legal/` before copying or distributing any upstream source.
