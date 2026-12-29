# Upstream notices and licence checks

The two Android source projects are GPL-3.0 projects, but their own additional attribution conditions must also be carried forward. The final distribution must retain the full upstream licence files and all third-party notices from the exact source revisions.

## Required Bridge Android credit

Keep this notice word for word in the new source README, the release/download page, and the in-app About / Licences screen:

> Based on Bridge by m4hdisa: https://github.com/m4hdisa/Bridge-Android

The derivative must have its own product name and icon. It must clearly state that it is changed from Bridge and is not the official Bridge app. Do not use the name Bridge or a confusingly similar name as the product name, package name or icon.

## MLMVPN credit

Clearly credit the original developer `mlmvpn` and link to:

https://github.com/mlmvpn/mlmvpn_android

Keep this visible wherever the new software is presented to end users, including the About screen and release page.

## Other bundled components

Aether, sing-box/libbox, Xray, Psiphon, Tor, Lantern, Telegram-derived Gereh components and other bundled libraries have their own licence terms. Maintain a per-component licence inventory and do not assume the top-level GPL notice replaces their notices.

## Before distribution

Copy the exact `LICENSE` and `ADDITIONAL-TERMS.md` files from the pinned upstream revisions into the final repository, alongside all files under each upstream `licenses/` directory. This starter kit does not substitute for legal review of the final binary distribution.
