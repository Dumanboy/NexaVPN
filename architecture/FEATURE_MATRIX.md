# Feature matrix and merge decisions

## What the sources already provide

| Capability | MLM Android base | Bridge Android | Merge decision |
|---|---|---|---|
| Android UI | Kotlin + Jetpack Compose | Kotlin + Jetpack Compose | Keep one MLM-based app shell; redesign branding separately. |
| Xray / V2Ray configs | VLESS, VMess, Trojan, Shadowsocks and multiple transports | VLESS, VMess, Trojan, Shadowsocks, Hysteria2, TUIC | Reuse the MLM parser/model where equivalent; add missing TUIC/Hysteria2 import paths only after protocol tests. |
| WARP | Aether/WARP, MASQUE, WireGuard and country/exit logic | Aether-based Free WARP and country choices | Do not embed two WARP cores. Compare behavior and port only missing country/fallback workflows. |
| Firefox VPN | FENIX engine | Firefox VPN account/location flow | Prefer one Firefox engine; compare auth, refresh, and failure recovery before porting UI. |
| Psiphon / alternate free routes | Psiphon and other independent engines | Psiphon used for country exits and alternate routes | Reuse MLM's engine; adapt Bridge's route composition only if tests prove it adds coverage. |
| SNI discovery | SNI/ECH-related anti-filtering and probes | Dedicated SNI finder and automatic fallback | Candidate for selective feature port; connect its result to the existing MLM tunnel manager. |
| Per-app routing | MLM adaptive per-app routing | Per-App / Full VPN modes | Keep MLM's routing authority; port only missing app-selection UX or policy rules. |
| Adaptive connection | FLUX and MAE | Auto route memory per network | Compare network fingerprinting and persistence; do not keep two competing auto-selectors. |
| Subscription management | MLM node/subscription managers | Subscription traffic, expiry and config count | Merge missing metadata fields into one subscription model. |
| Messenger | Gereh, end-to-end encrypted | No equivalent in the Android Bridge app | Preserve Gereh; do not replace it. |
| Cloud panel / config studio | Cloudflare panels and Config Studio | Not a direct equivalent | Preserve MLM capability. |
| Game booster / network scanner | Present in MLM | Limited ping/real-test UX | Keep MLM scanner and add only verified Bridge test improvements. |

## Important note

This matrix is based on the public READMEs and inspected project manifests. It is not a proof that every listed feature is implemented identically in every code path. Before any code is copied, each feature must be traced to its real implementation and tested on-device.

## First integration targets

1. **SNI Finder** — reuse Bridge's discovery UX and result model only after mapping it onto MLM's current SNI/ECH facilities.
2. **Country WARP flows** — check whether Bridge's WARP + Psiphon country workflow adds a route that MLM does not already offer. Keep one Aether/WARP engine.
3. **Protocol compatibility** — add focused tests for TUIC, Hysteria2 URI parsing, QR import and subscription links; preserve any protocol that MLM already supports.
4. **Connection quality** — compare Bridge's real-request testing with MLM's scanner; unify the result model rather than double-pinging.
5. **Per-app policy** — keep one source of truth for direct / VPN / block decisions and one VPN TUN owner.
