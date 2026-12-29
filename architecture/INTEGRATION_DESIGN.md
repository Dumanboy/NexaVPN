# Integration design

## Chosen base

Use `mlmvpn_android` as the Android application base because it already contains a broad multi-engine platform, cloud tools, network scanner, per-app adaptation and Gereh messenger. The Bridge-Android source is a feature donor, not a second application to install beside it.

## Runtime architecture

```text
NexaVPN UI (single Compose application)
              |
      Connection Orchestrator
              |
      Engine Registry / Policy
              |
     One MLM VPN/TUN Service
              |
   +----------+-----------+------------------+
   |                      |                  |
Existing MLM engines   Bridge-derived     Config / route
(Aether, Xray, Psiphon, features adapted   parsers and
Tor, Geph, etc.)       as adapters        subscriptions
```

The Bridge service implementation must not be registered as a second independent VPN controller. Extract reusable engine/config logic into adapters and route every start/stop request through the MLM service owner.

## Package boundary

Keep donor code under a clearly attributed package while porting, for example:

`app/src/main/java/app/nexavpn/integration/bridge/`

Do not copy entire UI files or AppModel wholesale. The two apps have different state models, storage keys, lifecycle assumptions and service ownership.

## VPN service invariant

- A single coordinator serializes connect/disconnect and network-change recovery.
- A connect request must acquire the VPN permission using Android's supported consent flow.
- Only one tunnel is installed by the app at a time.
- Switching providers first stops the active engine, verifies teardown, then starts the next engine.
- A failed startup must close file descriptors, TUN handles, child processes and temporary local proxies.
- Per-app allow/deny lists are applied in one place; never let each engine silently overwrite them.

## Native dependency strategy

Bridge-Android includes `libbox.aar` and native binaries (including Xray/Aether/free-way components). MLM also ships multiple native libraries and data assets, some via Git LFS. Do not copy all `.so` files blindly.

For each required native library:
1. Record its origin, version, ABI, hash and license.
2. Check JNI symbols and duplicate `.so` names before packaging.
3. Keep `arm64-v8a` and `armeabi-v7a` coverage consistent with the final release.
4. Run `zipalign`, APK Analyzer and on-device startup tests.
5. Verify the app does not load two copies of the same core through different JNI wrappers.

## Configuration migration

Build one canonical model for:
- URI schemes: VLESS, VMess, Trojan, Shadowsocks, Hysteria2 and TUIC;
- subscriptions and user-info fields (traffic, expiry, refresh interval);
- QR import, clipboard import and Android share intents;
- server test result and last-success timestamps;
- route mode (Full VPN / Per-App / Direct / Block) and app package names.

Never silently discard unsupported subscription entries. Show the protocol and the reason it is unsupported.

## Branding

Use a new name, icon, package ID and release namespace. Keep upstream attribution visible in the source README, release page and in-app About / Licences screen. The product must not imply it is the official MLMVPN or Bridge app.
