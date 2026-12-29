#!/usr/bin/env python3
"""Prepare the pinned NexaVPN GitHub Actions workflow for an Android APK without Messenger."""
from __future__ import annotations

import sys
from pathlib import Path

if len(sys.argv) > 2:
    raise SystemExit("usage: prepare-no-messenger.py [REPOSITORY_ROOT]")
ROOT = Path(sys.argv[1] if len(sys.argv) == 2 else ".").resolve()
WORKFLOW = ROOT / ".github/workflows/build-nexavpn.yml"
README = ROOT / "README.md"
if not WORKFLOW.is_file():
    raise SystemExit(f"Build workflow not found: {WORKFLOW}")
if not (ROOT / "scripts/nexavpn/strip-mlm-messenger.py").is_file():
    raise SystemExit("scripts/nexavpn/strip-mlm-messenger.py is missing")

s = WORKFLOW.read_text(encoding="utf-8")


def replace_once(old: str, new: str, label: str) -> None:
    global s
    count = s.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    s = s.replace(old, new, 1)


def replace_ensure(old: str, new: str, label: str) -> None:
    if old not in s:
        if new == "" or new in s:
            return
        raise SystemExit(f"{label}: neither the original nor prepared text is present")
    replace_once(old, new, label)


def remove_between(start: str, end: str, label: str) -> None:
    global s
    i = s.find(start)
    if i < 0:
        return
    j = s.find(end, i + len(start))
    if j < 0:
        raise SystemExit(f"{label}: workflow end marker not found")
    s = s[:i] + s[j:]

# Give the workflow and jobs an explicit no-messenger identity.
if "Build NexaVPN Android APK without embedded Messenger" not in s:
    replace_once(
        "name: Build NexaVPN full-source Android APK\n",
        "name: Build NexaVPN Android APK without embedded Messenger\n",
        "workflow name",
    )
if "NexaVPN no-messenger APK build" not in s:
    replace_once(
        "run-name: 'NexaVPN APK build #${{ github.run_number }}'\n",
        "run-name: 'NexaVPN no-messenger APK build #${{ github.run_number }}'\n",
        "workflow run name",
    )
replace_ensure(
    "    name: Integrate both source trees, test and build one APK\n",
    "    name: Integrate VPN and Bridge sources, exclude Messenger, test and build one APK\n",
    "Android job name",
)

# Remove the companion checkout that exists only to restore the missing chat source.
if "Vauth/mlmvpn_free" in s:
    remove_between(
        "      # The pinned MLM public snapshot omits mlm-chat/core and the Telegram/Media3\n",
        "      - uses: actions/checkout@v5\n        with:\n          repository: m4hdisa/Bridge-Android\n",
        "Vauth Messenger source checkout",
    )

# Remove Rust toolchain, cargo-ndk, chat-source restores and Messenger Rust compilation.
if "dtolnay/rust-toolchain@stable" in s:
    remove_between(
        "      - uses: dtolnay/rust-toolchain@stable\n",
        "      - name: Fetch and hash-check the required MLM Android AARs\n",
        "Messenger Rust/Telegram/Media3 build stages",
    )

# Native runtime bundle: retain the VPN .so files, but exclude Telegram's native library too.
replace_ensure(
    '          mkdir -p "$TMP" mlm-source/app/src/main/jniLibs/arm64-v8a mlm-source/app/src/main/jniLibs/armeabi-v7a mlm-source/chat/TMessagesProj/src/main/jniLibs/arm64-v8a mlm-source/chat/TMessagesProj/src/main/jniLibs/armeabi-v7a\n',
    '          mkdir -p "$TMP" mlm-source/app/src/main/jniLibs/arm64-v8a mlm-source/app/src/main/jniLibs/armeabi-v7a\n',
    "native extraction directories",
)
replace_ensure(
    '          unzip -o -q "$TMP/mlmvpn-1.2.45-arm64.apk" \'lib/arm64-v8a/*.so\' -x \'lib/arm64-v8a/libmlmchat.so\' -d "$TMP/x64"\n',
    '          unzip -o -q "$TMP/mlmvpn-1.2.45-arm64.apk" \'lib/arm64-v8a/*.so\' -x \'lib/arm64-v8a/libmlmchat.so\' \'lib/arm64-v8a/libtmessages.49.so\' -d "$TMP/x64"\n',
    "arm64 Messenger native exclusion",
)
replace_ensure(
    '          unzip -o -q "$TMP/mlmvpn-1.2.45-armeabi.apk" \'lib/armeabi-v7a/*.so\' -x \'lib/armeabi-v7a/libmlmchat.so\' -d "$TMP/x32"\n',
    '          unzip -o -q "$TMP/mlmvpn-1.2.45-armeabi.apk" \'lib/armeabi-v7a/*.so\' -x \'lib/armeabi-v7a/libmlmchat.so\' \'lib/armeabi-v7a/libtmessages.49.so\' -d "$TMP/x32"\n',
    "armeabi Messenger native exclusion",
)
replace_ensure(
    '          mv "$TMP/x64/lib/arm64-v8a/libtmessages.49.so" mlm-source/chat/TMessagesProj/src/main/jniLibs/arm64-v8a/\n',
    "",
    "arm64 Telegram library move",
)
replace_ensure(
    '          mv "$TMP/x32/lib/armeabi-v7a/libtmessages.49.so" mlm-source/chat/TMessagesProj/src/main/jniLibs/armeabi-v7a/\n',
    "",
    "armeabi Telegram library move",
)

# The last build failed while downloading the legacy native fallback from Appteka.
# Retry transient CDN/network failures with bounded connection and total timeouts.
retry_args = "--retry 5 --retry-all-errors --retry-delay 5 --connect-timeout 30 --max-time 240"
needle = 'curl -fsSL -A "$UA"'
if s.count(retry_args) == 4:
    pass
elif s.count(needle) == 4:
    s = s.replace(needle, f"curl -fsSL {retry_args} -A \"$UA\"")
else:
    raise SystemExit("Appteka curl commands drifted; refusing to weaken the download retry policy")

# Apply the strict source transformation after the two app trees are integrated and before audits.
replace_ensure(
    "      - name: Integrate MLM and Bridge into one package\n        run: bash scripts/integrate-nexavpn-sources.sh mlm-source bridge-source build/NexaVPN\n",
    "      - name: Integrate MLM VPN and Bridge into one package\n        run: bash scripts/integrate-nexavpn-sources.sh mlm-source bridge-source build/NexaVPN\n"
    "      - name: Exclude embedded Messenger from the Android APK\n"
    "        run: python3 scripts/nexavpn/strip-mlm-messenger.py build/NexaVPN\n",
    "no-messenger source transformation step",
)
replace_ensure(
    "            One universal NexaVPN APK with MLM VPN and embedded Bridge Mode.\n",
    "            One universal NexaVPN Android APK with MLM VPN and embedded Bridge Mode; the embedded MLM CHAT / Telegram / Media3 messenger is excluded.\n",
    "release description",
)
replace_ensure(
    "            The source archive includes the pinned source trees and integration changes. Note: the\n",
    "            The source archive includes the pinned VPN and Bridge source trees and integration changes with Messenger source and binaries removed. Note: the\n",
    "release provenance note",
)
replace_ensure(
    "          tag_name: nexavpn-${{ github.run_number }}\n",
    "          tag_name: v1.0.0\n",
    "NexaVPN semantic release tag",
)

for token in (
    "Vauth/mlmvpn_free", "mlmchat-core-source", "Restore omitted MLM Telegram",
    "Restore missing pinned MLM CHAT", "Build MLM Chat's native Rust core",
    "cargo-ndk", "dtolnay/rust-toolchain", "TMessagesProj",
):
    if token in s:
        raise SystemExit(f"Messenger-only workflow reference remains: {token}")
if "python3 scripts/nexavpn/strip-mlm-messenger.py build/NexaVPN" not in s:
    raise SystemExit("The workflow is missing the no-messenger source-strip step")
if "tag_name: v1.0.0" not in s:
    raise SystemExit("Initial GitHub release tag must match the integrated app version v1.0.0")
if s.count("libtmessages.49.so") != 2:
    raise SystemExit("The workflow must explicitly exclude libtmessages for both ABIs")
if s.count(retry_args) != 4:
    raise SystemExit("Retry policy was not applied to all four Appteka requests")
WORKFLOW.write_text(s, encoding="utf-8", newline="\n")

if README.is_file():
    r = README.read_text(encoding="utf-8")
    marker = "## Android APK scope"
    if marker not in r:
        r = r.rstrip() + "\n\n" + marker + "\n\n"
        r += (
            "The current Android APK intentionally excludes the embedded MLM CHAT / Telegram / Media3 "
            "messenger, its Rust chat core, Messenger-only widgets, services and native libraries. "
            "The MLM VPN app, its VPN engines and the integrated Bridge Mode remain included. "
            "Messenger, iOS, desktop and web builds are deferred to a later phase.\n"
        )
    r = r.replace(
        "The full build is automated by `.github/workflows/build-nexavpn.yml`",
        "The no-messenger Android build is automated by `.github/workflows/build-nexavpn.yml`",
    )
    version_note = (
        "\nThe initial APK version is `1.0.0`. The updater checks releases in this NexaVPN repository; "
        "when a future app version is prepared, increment the Android version and update the release tag "
        "in the workflow together.\n"
    )
    if "The initial APK version is `1.0.0`" not in r:
        r = r.rstrip() + "\n" + version_note
    README.write_text(r, encoding="utf-8", newline="\n")

README_FA = ROOT / "README.fa.md"
if README_FA.is_file():
    rf = README_FA.read_text(encoding="utf-8")
    marker_fa = "## محدودهٔ APK اندروید"
    if marker_fa not in rf:
        rf = rf.rstrip() + "\n\n" + marker_fa + "\n\n"
        rf += (
            "در این نسخه، پیام‌رسان داخلی MLM CHAT شامل Telegram/Media3، هستهٔ Rust چت، "
            "ویجت‌ها، سرویس‌ها و کتابخانه‌های بومی اختصاصی پیام‌رسان از APK حذف می‌شوند. "
            "برنامهٔ اصلی MLM VPN، موتورهای VPN و ادغام Bridge حفظ می‌شوند. "
            "نسخهٔ پیام‌رسان، iOS، دسکتاپ و وب به مرحلهٔ جداگانهٔ آینده موکول شده‌اند.\n"
        )
    README_FA.write_text(rf, encoding="utf-8", newline="\n")

print("Prepared NexaVPN Android-only workflow without embedded Messenger.")
print("Appteka downloads now use bounded retries; VPN and Bridge native libraries remain in scope.")
