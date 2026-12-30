# Current build status

This bundle adds the integration script and GitHub Actions workflow. No APK has been built or signed at this point. The GitHub repository connector denied write access (HTTP 403), so the repository update must be extracted into the repository root and pushed by its owner from Termux using `APPLY-IN-TERMUX.fa.md`. The workflow YAML and native-AAR staging instructions were corrected in patch v2.

After the push, the workflow will compile both upstream source trees into a single NexaVPN package, run unit tests, verify the release APK signature and publish a release if every job succeeds. Do not treat the ZIP itself as an APK.

Known source-provenance limitation: the current MLM upstream source omits some native binary artifacts. The workflow currently uses fixed SHA-256 checks for a legacy external binary bundle; the mirror's APK signing identity is not independently verified. This is disclosed in the workflow and release documentation.


## Security-release hardening (2026-12-30)

- Harden exported activities in both the merged MLM app and embedded Bridge manifest with an empty task affinity to mitigate task hijacking.
- Document the QUIC v1 AES header-protection operation as mandated by RFC 9001 §5.4.4 and narrowly suppress only the matching MobSF false positive.
- Exclude the preserved upstream Bridge provenance copy from static scanning; the compiled NexaVPN app and embedded module remain scanned.
- Upload a lightweight APK-only artifact and publish it as a clearly labelled pre-release when the protected release signing key is not valid.
