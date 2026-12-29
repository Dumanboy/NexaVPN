# NexaVPN third-party notices

NexaVPN combines and modifies the following Android projects:

1. MLM VPN Android — https://github.com/mlmvpn/mlmvpn_android — GPL-3.0 with its upstream additional attribution requirement. Credit mlmvpn and retain all source notices and licence texts.
2. Bridge Android — https://github.com/m4hdisa/Bridge-Android — GPL-3.0 plus `ADDITIONAL-TERMS.md`. The exact required attribution is:

   `Based on Bridge by m4hdisa: https://github.com/m4hdisa/Bridge-Android`

   Preserve the attribution in the app's About/Licences view, source README and release page. This derivative must use its own name and icon and must not present itself as the official Bridge app.

3. The final source archive also contains the original upstream licence files and the Bridge additional terms file.

The combined derivative remains GPL-derived. Distributors must provide the corresponding source and preserve all applicable copyright, licence and additional-term notices. Consult the complete upstream licence files before redistribution.

## Native binary provenance

Some prebuilt native files required by the pinned MLM app source are not present in the source repository. The current workflow accepts an external legacy binary bundle only when fixed SHA-256 checks match. The external mirror signature is not independently verified. This limitation is disclosed in the generated `NEXAVPN-MODIFICATIONS.md` and release notes; do not describe the current output as fully source-reproducible.

4. Gomobile runtime namespace re-packaging helper — adapted from `Vauth/mlmvpn_free`, commit `50a2f8eb63ec76ab6b5e02c2a2d07ea20ad114aa`, GPL-3.0. The helper is included with its upstream source/hash verification in `scripts/nexavpn/`; the GPL-3.0 text is retained in the combined source archive.
