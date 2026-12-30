#!/usr/bin/env python3
"""Patch the pinned MLM/Bridge merge for current Compose APIs and restore SoftEther MVC sources."""
from __future__ import annotations
import shutil
import subprocess
import sys
from pathlib import Path

EXPECTED_KITTOKU = "289fa2d4afb6ff4de8e597a175b75affd8fb8889"
KITTOKU_FILES = (
    "app/src/main/java/kittoku/mvc/control/Controller.kt",
    "app/src/main/java/kittoku/mvc/control/LogWriter.kt",
    "app/src/main/java/kittoku/mvc/control/NetworkObserver.kt",
)

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match in {path}, found {count}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")

def replace_many(path: Path, old: str, new: str, expected: int, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count != expected:
        raise SystemExit(f"{label}: expected {expected} matches in {path}, found {count}")
    path.write_text(text.replace(old, new), encoding="utf-8")

def patch_imports(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    for old in (
        "import androidx.compose.material3.DismissDirection\n",
        "import androidx.compose.material3.DismissValue\n",
        "import androidx.compose.material3.SwipeToDismiss\n",
        "import androidx.compose.material3.rememberDismissState\n",
    ):
        if text.count(old) != 1:
            raise SystemExit(f"Compose import mismatch in {path}: {old.strip()}")
        text = text.replace(old, "", 1)

    anchor = "import androidx.compose.material3.ExperimentalMaterial3Api\n"
    if text.count(anchor) != 1:
        raise SystemExit(f"Compose import anchor not found in {path}")
    additions = (
        "import androidx.compose.material3.SwipeToDismissBox\n"
        "import androidx.compose.material3.SwipeToDismissBoxValue\n"
        "import androidx.compose.material3.rememberSwipeToDismissBoxState\n"
    )
    text = text.replace(anchor, anchor + additions, 1)
    if "import androidx.compose.runtime.LaunchedEffect\n" not in text:
        anchor_runtime = "import androidx.compose.runtime.Composable\n"
        if text.count(anchor_runtime) != 1:
            raise SystemExit(f"LaunchedEffect import anchor missing in {path}")
        text = text.replace(anchor_runtime, anchor_runtime + "import androidx.compose.runtime.LaunchedEffect\n", 1)
    path.write_text(text, encoding="utf-8")

def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: patch-nexavpn-app-source.py MERGED_PROJECT KITTOKU_SOURCE")
    project = Path(sys.argv[1]).resolve()
    kittoku = Path(sys.argv[2]).resolve()
    if not (project / "app/build.gradle").is_file():
        raise SystemExit("Merged NexaVPN project is missing app/build.gradle")
    if not (project / "bridge-integration/build.gradle").is_file():
        raise SystemExit("Merged NexaVPN project is missing bridge-integration/build.gradle")

    # QUIC v1 requires AES header-protection as a one-block AES operation
    # (RFC 9001 section 5.4.4). This is not bulk-data encryption; document and
    # narrowly suppress MobSF's generic AES-ECB warning at the mandated call.
    quic_probe = project / "app/src/main/java/com/mlmvpn/scanner/engines/amnezia/QuicCertProbe.kt"
    replace_once(
        quic_probe,
        '        Cipher.getInstance("AES/ECB/NoPadding").apply { init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES")) }.doFinal(sample)',
        '        Cipher.getInstance("AES/ECB/NoPadding").apply { init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES")) }.doFinal(sample) // nosemgrep: android_kotlin_aes_ecb',
        "RFC 9001 QUIC header-protection AES exception",
    )

    # Bridge's 2026 Compose BOM selects Compose 1.11.x / Material3 1.4.x.
    # The pinned MLM app still fences Kotlin 2.1.0 and Lifecycle 2.7.0, which
    # makes the merged debug test runtime impossible to resolve. Upgrade the
    # compiler and the two atomic dependency groups together before Gradle runs.
    root_gradle = project / "build.gradle"
    app_gradle = project / "app/build.gradle"
    replace_once(
        root_gradle,
        "ext.kotlin_version = '2.1.0'",
        "ext.kotlin_version = '2.2.10'",
        "Kotlin compiler alignment",
    )
    replace_once(
        app_gradle,
        'version { strictly("2.7.0") }',
        'version { strictly("2.9.4") }',
        "AndroidX Lifecycle constraint alignment",
    )
    replace_many(
        app_gradle,
        'version { strictly("2.1.0") }',
        'version { strictly("2.2.10") }',
        3,
        "Kotlin standard-library constraint alignment",
    )
    replace_many(
        app_gradle,
        "androidx.lifecycle:lifecycle-viewmodel-ktx:2.7.0",
        "androidx.lifecycle:lifecycle-viewmodel-ktx:2.9.4",
        1,
        "Lifecycle ViewModel dependency alignment",
    )
    replace_many(
        app_gradle,
        "androidx.lifecycle:lifecycle-livedata-ktx:2.7.0",
        "androidx.lifecycle:lifecycle-livedata-ktx:2.9.4",
        1,
        "Lifecycle LiveData dependency alignment",
    )
    replace_many(
        app_gradle,
        "androidx.lifecycle:lifecycle-runtime-ktx:2.7.0",
        "androidx.lifecycle:lifecycle-runtime-ktx:2.9.4",
        1,
        "Lifecycle Runtime dependency alignment",
    )
    replace_many(
        app_gradle,
        "androidx.lifecycle:lifecycle-runtime-compose:2.7.0",
        "androidx.lifecycle:lifecycle-runtime-compose:2.9.4",
        1,
        "Lifecycle Compose dependency alignment",
    )
    replace_once(
        app_gradle,
        "// The standard library follows the compiler (Kotlin 2.1.0).",
        "// The standard library follows the compiler (Kotlin 2.2.10).",
        "Kotlin standard-library documentation",
    )

    actual = subprocess.check_output(["git", "-C", str(kittoku), "rev-parse", "HEAD"], text=True).strip()
    if actual != EXPECTED_KITTOKU:
        raise SystemExit(f"Kittoku source pin mismatch: expected {EXPECTED_KITTOKU}, got {actual}")

    # Material3 1.4 removed SwipeToDismiss; use its current replacement.
    amz = project / "app/src/main/java/com/mlmvpn/scanner/ui/amnezia/AmzServersScreen.kt"
    outline = project / "app/src/main/java/com/mlmvpn/scanner/ui/outline/OutlineServersPage.kt"
    psiphon = project / "app/src/main/java/com/mlmvpn/scanner/ui/tunnel/PsiphonPages.kt"
    for path in (amz, outline):
        patch_imports(path)

    old_amz = """    val dismiss = rememberDismissState(
        confirmValueChange = { v ->
            if (v == DismissValue.DismissedToStart) { currentDelete(); true } else false
        },
        positionalThreshold = { total -> total * 0.5f },
    )
    SwipeToDismiss(
        state = dismiss,
        directions = setOf(DismissDirection.EndToStart),
        background = {
            val moving = dismiss.dismissDirection != null
            if (moving) {
                val armed = dismiss.targetValue == DismissValue.DismissedToStart
                Box(
                    Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 3.dp)
                        .clip(RoundedCornerShape(16.dp)).background(if (armed) Ios.Red else Ios.Red.copy(alpha = 0.45f))
                        .padding(horizontal = 22.dp),
                    contentAlignment = Alignment.CenterEnd,
                ) { Icon(Icons.Default.Delete, contentDescription = null, tint = Color.White) }
            }
        },
        dismissContent = { ServerRow(model, onClick, onLongClick) },
    )"""
    new_amz = """    val dismiss = rememberSwipeToDismissBoxState(
        positionalThreshold = { total -> total * 0.5f },
    )
    SwipeToDismissBox(
        state = dismiss,
        enableDismissFromStartToEnd = false,
        enableDismissFromEndToStart = true,
        backgroundContent = {
            val moving = dismiss.dismissDirection != SwipeToDismissBoxValue.Settled
            if (moving) {
                val armed = dismiss.targetValue == SwipeToDismissBoxValue.EndToStart
                Box(
                    Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 3.dp)
                        .clip(RoundedCornerShape(16.dp)).background(if (armed) Ios.Red else Ios.Red.copy(alpha = 0.45f))
                        .padding(horizontal = 22.dp),
                    contentAlignment = Alignment.CenterEnd,
                ) { Icon(Icons.Default.Delete, contentDescription = null, tint = Color.White) }
            }
        },
        onDismiss = { direction ->
            if (direction == SwipeToDismissBoxValue.EndToStart) currentDelete()
        },
        content = { ServerRow(model, onClick, onLongClick) },
    )"""
    replace_once(amz, old_amz, new_amz, "Amnezia swipe migration")

    old_outline = """    val dismiss = rememberDismissState(
        confirmValueChange = { v -> if (v == DismissValue.DismissedToStart) { currentDelete(); true } else false },
        positionalThreshold = { total -> total * 0.5f },
    )
    SwipeToDismiss(
        state = dismiss,
        directions = setOf(DismissDirection.EndToStart),
        background = {
            if (dismiss.dismissDirection != null) {
                val armed = dismiss.targetValue == DismissValue.DismissedToStart
                Box(
                    Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 3.dp)
                        .clip(RoundedCornerShape(16.dp)).background(if (armed) Ios.Red else Ios.Red.copy(alpha = 0.45f)).padding(horizontal = 22.dp),
                    contentAlignment = Alignment.CenterEnd,
                ) { Icon(Icons.Default.Delete, contentDescription = null, tint = Color.White) }
            }
        },
        dismissContent = { ServerRow(model, onClick, onLongClick, onStar) },
    )"""
    new_outline = """    val dismiss = rememberSwipeToDismissBoxState(
        positionalThreshold = { total -> total * 0.5f },
    )
    SwipeToDismissBox(
        state = dismiss,
        enableDismissFromStartToEnd = false,
        enableDismissFromEndToStart = true,
        backgroundContent = {
            if (dismiss.dismissDirection != SwipeToDismissBoxValue.Settled) {
                val armed = dismiss.targetValue == SwipeToDismissBoxValue.EndToStart
                Box(
                    Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 3.dp)
                        .clip(RoundedCornerShape(16.dp)).background(if (armed) Ios.Red else Ios.Red.copy(alpha = 0.45f)).padding(horizontal = 22.dp),
                    contentAlignment = Alignment.CenterEnd,
                ) { Icon(Icons.Default.Delete, contentDescription = null, tint = Color.White) }
            }
        },
        onDismiss = { direction ->
            if (direction == SwipeToDismissBoxValue.EndToStart) currentDelete()
        },
        content = { ServerRow(model, onClick, onLongClick, onStar) },
    )"""
    replace_once(outline, old_outline, new_outline, "Outline swipe migration")

    for path, expected in ((amz, 1), (outline, 1), (psiphon, 2)):
        replace_many(path, ".animateItemPlacement()", ".animateItem()", expected, "Lazy item animation migration")

    # Keep Bridge's tests in their own Android library module. They use internal
    # Bridge APIs and the module's libbox AAR; copying them into :app breaks Kotlin
    # friend visibility and removes the AAR's generated supertypes from the test classpath.
    bridge_gradle = project / "bridge-integration/build.gradle"
    bridge_gradle_text = bridge_gradle.read_text(encoding="utf-8")
    bridge_test_deps = (
        "    testImplementation 'androidx.test:core:1.6.1'\n"
        "    testImplementation 'androidx.test.ext:junit:1.2.1'\n"
    )
    for dependency in bridge_test_deps.splitlines(keepends=True):
        if dependency.strip() and dependency.strip() not in bridge_gradle_text:
            anchor = "    testImplementation 'junit:junit:4.13.2'\n"
            if bridge_gradle_text.count(anchor) != 1:
                raise SystemExit("Cannot locate Bridge test dependency anchor")
            bridge_gradle_text = bridge_gradle_text.replace(anchor, anchor + dependency, 1)

    bridge_test_options = """    testOptions {
        unitTests {
            includeAndroidResources = true
            all {
                systemProperty 'roborazzi.test.record', 'true'
                // Robolectric fetches android-all at test runtime outside Gradle's retry/cache.
                // Use the documented Maven mirror so one Maven Central blip cannot fail every class.
                systemProperty 'robolectric.dependency.repo.url', 'https://maven.aliyun.com/repository/public'
                systemProperty 'robolectric.dependency.repo.id', 'public'
            }
        }
    }
"""
    if "unitTests {\n            includeAndroidResources = true" not in bridge_gradle_text:
        anchor = "android {\n"
        if bridge_gradle_text.count(anchor) != 1:
            raise SystemExit("Cannot locate Bridge Android block for Robolectric options")
        bridge_gradle_text = bridge_gradle_text.replace(anchor, anchor + bridge_test_options, 1)
    bridge_gradle.write_text(bridge_gradle_text, encoding="utf-8")

    # Restore the missing Kittoku SoftEther MVC control layer from its immutable source commit.
    control_src = kittoku / "app/src/main/java/kittoku/mvc/control"
    control_dst = project / "app/src/main/java/kittoku/mvc/control"
    control_dst.mkdir(parents=True, exist_ok=True)
    for rel in KITTOKU_FILES:
        source = kittoku / rel
        if not source.is_file():
            raise SystemExit(f"Missing pinned Kittoku file: {rel}")
        shutil.copy2(source, control_dst / source.name)

    # LogWriter depends on DocumentFile; the merged MLM app did not declare it.
    app_gradle = project / "app/build.gradle"
    gradle_text = app_gradle.read_text(encoding="utf-8")
    docfile_dep = "    implementation 'androidx.documentfile:documentfile:1.1.0'\n"
    if docfile_dep not in gradle_text:
        anchor = "dependencies {\n"
        if gradle_text.count(anchor) != 1:
            raise SystemExit("Cannot locate app dependency block for DocumentFile")
        gradle_text = gradle_text.replace(anchor, anchor + docfile_dep, 1)
        app_gradle.write_text(gradle_text, encoding="utf-8")

    # Retain Kittoku licence texts with the app and add the source pin to notices.
    kittoku_licences = project / "app/src/main/assets/licenses/kittoku"
    kittoku_licences.mkdir(parents=True, exist_ok=True)
    for name in ("LICENSE", "SOFTETHER_LICENSE"):
        src = kittoku / name
        if not src.is_file():
            raise SystemExit(f"Missing Kittoku licence file: {name}")
        shutil.copy2(src, kittoku_licences / name)

    notices = project / "THIRD-PARTY-NOTICES.md"
    notice_text = notices.read_text(encoding="utf-8") if notices.exists() else "# Third-party notices\n"
    kittoku_notice = (
        "\n## Kittoku Minimum VPN Client for SoftEther VPN\n"
        "Repository: https://github.com/kittoku/Minimum-VPN-Client-for-SoftEther-VPN\n"
        f"Source commit: {EXPECTED_KITTOKU}\n"
        "The SoftEther MVC controller, log writer and network observer are included from this pinned source. "
        "See app/src/main/assets/licenses/kittoku/LICENSE and SOFTETHER_LICENSE.\n"
    )
    if "## Kittoku Minimum VPN Client for SoftEther VPN" not in notice_text:
        notices.write_text(notice_text.rstrip() + "\n" + kittoku_notice, encoding="utf-8")

    # Add an in-app third-party credit while keeping Bridge's required attribution first.
    credits = project / "bridge-integration/src/main/java/io/github/m4hdisa/bridge/ui/OtherScreens.kt"
    credit_anchor = 'Text("MLM VPN source: https://github.com/mlmvpn/mlmvpn_android", style = MaterialTheme.typography.bodySmall)'
    kittoku_credit = (
        credit_anchor
        + '\n                    Text("SoftEther VPN implementation: Kittoku — https://github.com/kittoku/Minimum-VPN-Client-for-SoftEther-VPN", style = MaterialTheme.typography.bodySmall)'
    )
    if credits.is_file():
        replace_once(credits, credit_anchor, kittoku_credit, "Kittoku in-app attribution")

    # Ensure no obsolete Compose APIs remain after transformation.
    for path in (amz, outline, psiphon):
        content = path.read_text(encoding="utf-8")
        for obsolete in ("SwipeToDismiss(", "rememberDismissState(", "animateItemPlacement()"):
            if obsolete in content:
                raise SystemExit(f"Obsolete Compose API remains in {path}: {obsolete}")

    print("NexaVPN source fixes applied: Compose migration, Kittoku SoftEther MVC, Robolectric resources, licences.")
    print(f"Kittoku source pinned and validated: {EXPECTED_KITTOKU}")

if __name__ == "__main__":
    main()
