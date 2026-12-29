#!/usr/bin/env python3
"""Strip the pinned MLM CHAT / Telegram / Media3 app feature from generated NexaVPN source.

The script is version-specific by design. It fails on drift rather than leaving unresolved
Messenger references or silently deleting unrelated VPN components.
"""
from __future__ import annotations

import re
import shutil
import sys
import zipfile
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: strip-mlm-messenger.py GENERATED_NEXAVPN_SOURCE")
ROOT = Path(sys.argv[1]).resolve()
APP = ROOT / "app"

for required in (
    APP / "build.gradle",
    ROOT / "settings.gradle",
    ROOT / "bridge-integration/build.gradle",
    APP / "src/main/AndroidManifest.xml",
    APP / "src/main/java/com/mlmvpn/scanner/MlmApp.kt",
    APP / "src/main/java/com/mlmvpn/scanner/CrashReporter.kt",
):
    if not required.is_file():
        raise SystemExit(f"Not the expected generated NexaVPN source; missing {required}")


def read(rel: str) -> str:
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"Required pinned source missing: {rel}")
    return path.read_text(encoding="utf-8")


def write(rel: str, data: str) -> None:
    (ROOT / rel).write_text(data, encoding="utf-8", newline="\n")


def replace_once(rel: str, old: str, new: str, label: str) -> None:
    data = read(rel)
    count = data.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match in {rel}, found {count}")
    write(rel, data.replace(old, new, 1))


def remove_between(rel: str, start: str, end: str, label: str) -> None:
    data = read(rel)
    i = data.find(start)
    j = data.find(end, i + len(start)) if i >= 0 else -1
    if i < 0 or j < 0:
        raise SystemExit(f"{label}: source markers changed in {rel}")
    write(rel, data[:i] + data[j:])


def remove_regex(rel: str, pattern: str, label: str, required: bool = True) -> None:
    data = read(rel)
    updated, count = re.subn(pattern, "\n", data, count=1)
    if count > 1 or (count != 1 and required):
        raise SystemExit(f"{label}: expected exactly one match in {rel}, found {count}")
    write(rel, updated)


def delete(rel: str) -> None:
    path = ROOT / rel
    if path.is_dir():
        shutil.rmtree(path)
    elif path.is_file() or path.is_symlink():
        path.unlink()


# A. Gradle: keep the main :app module and all non-Messenger dependency repositories.
write("settings.gradle", '''pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri("$rootDir/local-maven")
            content { includeGroup("com.android.tools") }
        }
        google()
        mavenCentral()
    }
}

include ':app'
include ':bridge-integration'
rootProject.name = "NexaVPN"
''')

gradle = read("app/build.gradle")
patterns = [
    (r"(?ms)^    // MLM CHAT: the Telegram fork's application-side build step.*?^    id 'org\.telegram\.build-app-plugin'\n", "Telegram Gradle plugin"),
    (r"(?ms)^    // MLM CHAT: the Telegram fork opens assets/emoji\.pack.*?^    }\n\n", "Telegram noCompress rule"),
    (r"(?ms)^// MLM CHAT: the Telegram fork carries its own modified androidx\.recyclerview.*?^}\n\n", "Telegram RecyclerView exclusion"),
    (r"(?ms)^    // MLM CHAT \(PLAN 13, T4/T23\): the Telegram Android fork, run in the .*?process\.\n    implementation project\(':TMessagesProj'\)\n", "TMessagesProj dependency"),
]
for pattern, label in patterns:
    gradle, count = re.subn(pattern, "", gradle, count=1)
    if count != 1:
        raise SystemExit(f"{label}: expected one pinned block, found {count}")
write("app/build.gradle", gradle)

# B. Application startup: use Android Application and retain every VPN initialization below it.
rel = "app/src/main/java/com/mlmvpn/scanner/MlmApp.kt"
data = read(rel)
data, count = re.subn(
    r"(?s)/\*\*\n \* Exists purely so the crash reporter is installed.*?\*/\nclass MlmApp : org\.telegram\.messenger\.ApplicationLoader\(\) \{",
    "/** Initializes crash reporting and VPN engine infrastructure in each app process. */\nclass MlmApp : Application() {",
    data,
    count=1,
)
if count != 1:
    raise SystemExit("MlmApp ApplicationLoader declaration has changed")
for pattern, label in (
    (r"(?m)^\s*override fun isTelegramProcess\(\): Boolean = .*\n", "Telegram process override"),
    (r"(?m)^\s*override fun onGetApplicationId\(\): String = .*\n", "Telegram application ID override"),
):
    data, count = re.subn(pattern, "", data, count=1)
    if count != 1:
        raise SystemExit(f"MlmApp: missing {label}")
start = "        if (isTelegramProcess()) {\n"
end = "        super.onCreate()\n        // Started before the first unlock after a reboot"
i = data.find(start)
j = data.find(end, i + len(start)) if i >= 0 else -1
if i < 0 or j < 0:
    raise SystemExit("MlmApp: could not isolate Messenger-only startup branch")
data = data[:i] + data[j:]
data, count = re.subn(
    r"(?m)^        // «گره» listens for messages while the app is open or not .*?\n"
    r"        // :chat process\); started here too, so opening MLMVPN is enough after an update or a kill\.\n"
    r"        if \(mainProcess\) org\.mlmvpn\.chat\.bridge\.GerehService\.startIfReady\(this\)\n",
    "",
    data,
    count=1,
)
if count != 1:
    raise SystemExit("MlmApp: missing Messenger foreground-service startup block")
write(rel, data)

# C. Remove Messenger-only crash watchdog, retaining general crash reporting.
remove_between(
    "app/src/main/java/com/mlmvpn/scanner/CrashReporter.kt",
    "    /**\n     * MLM CHAT: the watchdog of the chat process",
    "    /**\n     * Hands the system a line to keep with this process:",
    "Messenger crash watchdog",
)

# D. Delete Messenger-only source packages and entry points.
for rel in (
    "app/src/main/java/com/mlmvpn/scanner/chat",
    "app/src/main/java/com/mlmvpn/scanner/data/GerehAppLinks.kt",
    "app/src/main/java/com/mlmvpn/scanner/data/GerehCloudLink.kt",
    "app/src/main/java/com/mlmvpn/scanner/data/GerehConfigLink.kt",
    "app/src/main/java/com/mlmvpn/scanner/ui/GerehImportActivity.kt",
    "app/src/main/java/com/mlmvpn/scanner/ui/home/GerehTileMenu.kt",
    "app/src/main/java/com/mlmvpn/scanner/widget/GerehWidget.kt",
):
    delete(rel)

# E. Remove the Messenger tile, menu, deep links and home-layout compatibility code.
remove_between(
    "app/src/main/java/com/mlmvpn/scanner/ui/home/HomeDestinations.kt",
    "        // «MLM CHAT»: phone-to-phone chat with no server, on the Telegram Android fork (mlm-chat/docs,\n",
    '        HomeApp("masque",',
    "Messenger home destination",
)
replace_once(
    "app/src/main/java/com/mlmvpn/scanner/ui/home/HomeDestinations.kt",
    '        "scout", "mlmchat",\n', '        "scout",\n', "Messenger default home position",
)
replace_once(
    "app/src/main/java/com/mlmvpn/scanner/ui/home/HomeDestinations.kt",
    '"tgproxy", "widgetstudio", "mlmchat" -> Category.TOOLS',
    '"tgproxy", "widgetstudio" -> Category.TOOLS',
    "Messenger category",
)
replace_once(
    "app/src/main/java/com/mlmvpn/scanner/ui/home/HomeDrag.kt",
    '''                    if (fromFolder == null && held is BoardItem.App && held.app.id == com.mlmvpn.scanner.chat.MlmChat.TILE_ID) {
                        // the Gereh tile's own menu; edit mode is one of its rows (GerehTileMenu)
                        GerehTileMenu.open.value = true
                    } else {
                        onEnterEditMode()
                        start(press.change.id, press.change.position)
                    }
''',
    '''                    onEnterEditMode()
                    start(press.change.id, press.change.position)
''',
    "Messenger long-press branch",
)
replace_once(
    "app/src/main/java/com/mlmvpn/scanner/ui/home/HomeLayoutStore.kt",
    '''    fun load(context: Context): List<BoardItem> = withoutRemoved(context, loadAll(context))

    /** Gereh taken out of the app (q3): its tile is nowhere, as if the app never had it. */
    private fun withoutRemoved(context: Context, items: List<BoardItem>): List<BoardItem> {
        if (!com.mlmvpn.scanner.chat.MlmChat.removed(context)) return items
        val gereh = com.mlmvpn.scanner.chat.MlmChat.TILE_ID
        return items.mapNotNull { item ->
            when (item) {
                is BoardItem.App -> item.takeIf { it.id != gereh }
                is BoardItem.Folder -> item.copy(apps = item.apps.filter { it.id != gereh }).takeIf { it.apps.isNotEmpty() }
            }
        }
    }

''',
    '''    fun load(context: Context): List<BoardItem> = loadAll(context)

''',
    "Messenger home-layout filter",
)
remove_between(
    "app/src/main/java/com/mlmvpn/scanner/ui/AppScreen.kt",
    "    // A chat's card named a row of Settings (WidgetOpen.openSetting, q12): Settings on its page,\n",
    "    // The update check still runs, and it no longer says anything.\n",
    "Messenger settings deep link",
)
replace_once(
    "app/src/main/java/com/mlmvpn/scanner/ui/AppScreen.kt",
    '''                        // «MLM CHAT» is the Telegram fork's own screen in the :chat process, not a tab.
                        app.id == com.mlmvpn.scanner.chat.MlmChat.TILE_ID -> com.mlmvpn.scanner.chat.MlmChat.open(context)
''',
    "",
    "Messenger tile launch branch",
)
replace_once(
    "app/src/main/java/com/mlmvpn/scanner/ui/home/HomeScreen.kt",
    "    GerehTileMenuDialog(onEditHome = { editMode = true }, onRemoved = { order = HomeLayoutStore.load(context) })\n",
    "",
    "Messenger menu dialog",
)

# Remove the Messenger restore control from the general Settings screen.
remove_regex(
    "app/src/main/java/com/mlmvpn/scanner/ui/settings/SettingsScreen.kt",
    r"(?ms)^                // Gereh taken out from its tile's menu \(q3\): the one way back\n.*?^                }\n(?=            }\n\n            SettingsSectionHeader\(stringResource\(R.string.settings_group_about\)\)\n)",
    "Messenger restore control in Settings",
)

# F. Remove Messenger-only Widget Studio/locale/refresh hooks; retain normal VPN method widgets.
rel = "app/src/main/java/com/mlmvpn/scanner/ui/widgetstudio/WidgetStudioScreen.kt"
data = read(rel)
for line in (
    "import com.mlmvpn.scanner.chat.MlmChat\n",
    "import com.mlmvpn.scanner.widget.GerehWidgets\n",
):
    if data.count(line) != 1:
        raise SystemExit("Widget Studio Messenger import changed")
    data = data.replace(line, "", 1)
old = "val placed = if (m == MlmChat.TILE_ID) GerehWidgets.requestPin(context) else MethodWidgets.requestPin(context, m)"
if data.count(old) != 1:
    raise SystemExit("Widget Studio Messenger add-widget branch changed")
data = data.replace(old, "val placed = MethodWidgets.requestPin(context, m)", 1)
start = "        // Gereh is not a way of connecting, so it is not in the list below: its widget shows the\n"
end = '            SettingsSectionHeader(tr("روش‌های اتصال", "Connection methods"))\n        }\n'
i = data.find(start)
j = data.find(end, i + len(start)) if i >= 0 else -1
if i < 0 or j < 0:
    raise SystemExit("Widget Studio Messenger widget section changed")
data = data[:i] + '        SettingsSectionHeader(tr("روش‌های اتصال", "Connection methods"))\n' + data[j + len(end):]
write(rel, data)
replace_once(
    "app/src/main/java/com/mlmvpn/scanner/widget/WidgetUpdater.kt",
    "        // It wears the method widgets' style, and speaks the app's language.\n        GerehWidgets.refresh(context)\n",
    "",
    "Messenger widget refresh",
)
replace_once(
    "app/src/main/java/com/mlmvpn/scanner/utils/AppLocaleManager.kt",
    "        // Gereh follows MLMVPN's language unless its own setting says otherwise (GerehLocale).\n        org.mlmvpn.chat.bridge.GerehService.languageChanged(context)\n",
    "",
    "Messenger language callback",
)
# This synchronous commit is still harmless and preserves the user's chosen language before
# subsequent app components reload locale resources; only its Messenger-specific comment is gone.
replace_once(
    "app/src/main/java/com/mlmvpn/scanner/utils/AppLocaleManager.kt",
    "        // commit, not apply: Gereh (the :chat process) reads this file as soon as it is told below.\n",
    "",
    "Messenger locale synchronization comment",
)

# G. Remove the settings deep-link side channel from WidgetOpen, not ordinary widget launching.
rel = "app/src/main/java/com/mlmvpn/scanner/widget/WidgetOpen.kt"
data = read(rel)
data, count = re.subn(
    r"(?ms)^    /\*\* A row of Settings a chat's card names.*?^    }\n\n(?=    /\*\* Called by MainActivity)",
    "",
    data,
    count=1,
)
if count != 1:
    raise SystemExit("WidgetOpen Messenger settings API changed")
data, count = re.subn(
    r"(?ms)^        intent\?\.getStringExtra\(EXTRA_OPEN_SETTING\).*?^        }\n",
    "",
    data,
    count=1,
)
if count != 1 or "EXTRA_OPEN_SETTING" in data or "pendingSetting" in data:
    raise SystemExit("WidgetOpen still contains Messenger settings deep-link code")
write(rel, data)

# H. Remove only the special :chat process exemption; keep VPN/helper-process safety checks.
rel = "app/src/main/java/com/mlmvpn/scanner/utils/BackgroundGuard.kt"
old_doc = ''' * Two minutes after the last screen closes, if no foreground service of ours is running outside
 * `:chat` (no tunnel, no game boost, no Scout run: those keep their notification and their work),
 * this stops the IP scan and ends every child process of this app and every helper process but the
 * main one and `:chat`. Coming back before then cancels it. Nothing runs while a VPN is up.
'''
new_doc = ''' * Two minutes after the last screen closes, if no foreground service of ours is running
 * (no tunnel, no game boost, no Scout run: those keep their notification and their work), this
 * stops the IP scan and ends every helper process except the main process. Coming back before
 * then cancels it. Nothing runs while a VPN is up.
'''
replace_once(rel, old_doc, new_doc, "BackgroundGuard process documentation")
replace_once(
    rel,
    '    /** A foreground service of ours in any process but `:chat` (Gereh keeps its own). */',
    "    /** Whether one of this app's foreground services is running. */",
    "BackgroundGuard service documentation",
)
replace_once(
    rel,
    '''        val chat = "${context.packageName}:chat"
        return services.any { it.foreground && it.service.packageName == context.packageName && it.process != chat }
''',
    '''        return services.any { it.foreground && it.service.packageName == context.packageName }
''',
    "BackgroundGuard foreground service filter",
)
replace_once(
    rel,
    '    /** Helper app processes (test and engine hosts); never the main process or `:chat`. */',
    "    /** Helper app processes (test and engine hosts); never kill the main process. */",
    "BackgroundGuard helper documentation",
)
replace_once(
    rel,
    '        val keep = setOf(context.packageName, "${context.packageName}:chat")',
    "        val keep = setOf(context.packageName)",
    "BackgroundGuard process allow-list",
)

# I. Remove Messenger-only updater bridge and point app updates at NexaVPN's own releases.
rel = "app/src/main/java/com/mlmvpn/scanner/update/UpdateChecker.kt"
data = read(rel)
replace_old = '    private const val REPO = "mlmvpn/mlmvpn_android"\n'
if data.count(replace_old) != 1:
    raise SystemExit("UpdateChecker: upstream repository constant changed")
data = data.replace(replace_old, '    private const val REPO = "Dumanboy/NexaVPN"\n', 1)
data = data.replace('"mlmvpn-android"', '"nexavpn-android"', 1)
data, count = re.subn(r"(?m)^    /\*\* The newest public release a check has seen.*?\*/\n    private const val LATEST_FILE = \"latest_release\"\n", "", data, count=1)
if count != 1:
    raise SystemExit("UpdateChecker: Messenger latest-release cache constant missing")
data, count = re.subn(
    r"(?ms)^    /\*\* The newest public release a check has seen .*?^    fun autoDownloadOnWifi\(",
    "    fun autoDownloadOnWifi(",
    data,
    count=1,
)
if count != 1:
    raise SystemExit("UpdateChecker: could not isolate Messenger-only latestKnown helper")
data, count = re.subn(
    r"(?m)^\s*// a file, not a preference: Gereh reads it from its own process \(T75\)\n"
    r"\s*runCatching \{ File\(context\.filesDir, LATEST_FILE\)\.writeText\(tag\) \}\n?",
    "",
    data,
    count=1,
)
if count != 1:
    raise SystemExit("UpdateChecker: Messenger latest-release cache write is missing")
if "LATEST_FILE" in data or "latestKnown" in data or ":chat" in data or "Gereh" in data:
    raise SystemExit("UpdateChecker still contains Messenger-specific update hooks")
data = data.replace('return File(dir, "mlmvpn-${info.versionName}.apk")', 'return File(dir, "nexavpn-${info.versionName}.apk")', 1)
write(rel, data)

# J. Remove Messenger-only manifest components and resources.
remove_regex(
    "app/src/main/AndroidManifest.xml",
    r"(?s)<activity\b(?=[^>]*[A-Za-z0-9_]+:name=\"\.ui\.GerehImportActivity\")[^>]*/>",
    "Messenger import activity manifest entry",
    required=False,
)
remove_regex(
    "app/src/main/AndroidManifest.xml",
    r"(?s)<receiver\b(?=[^>]*[A-Za-z0-9_]+:name=\"\.widget\.GerehWidget\")[^>]*>.*?</receiver>",
    "Messenger widget manifest entry",
    required=False,
)
for path in (APP / "src/main/res").glob("values*/strings.xml"):
    text = path.read_text(encoding="utf-8")
    text, _ = re.subn(
        r'<string\s+name="(?:home_mlmchat|mlmchat_[^"]*|gereh_[^"]*)"[^>]*>.*?</string>',
        "",
        text,
        flags=re.S,
    )
    path.write_text(text, encoding="utf-8", newline="\n")
for resource in (APP / "src/main/res").rglob("*"):
    if resource.is_file() and (
        resource.stem.startswith("gereh")
        or resource.stem.startswith("mlmchat")
        or resource.stem == "widget_gereh"
    ):
        resource.unlink()
for rel in ("chat", "mlm-chat"):
    delete(rel)

# J. Exclude Messenger native libraries, but do not touch any VPN or Bridge .so files.
jni = APP / "src/main/jniLibs"
if jni.exists():
    for path in jni.rglob("*"):
        if path.is_file() and (path.name == "libmlmchat.so" or path.name.startswith("libtmessages")):
            path.unlink()

# K. Fail closed if references remain in executable app source/build/manifest files.
forbidden = re.compile(
    r"org\.telegram(?:\.|$)|org\.mlmvpn\.chat\.bridge|MlmChat|GerehTileMenu|GerehWidgets|"
    r"GerehService|GerehWipe|GerehConfigLink|GerehCloudLink|GerehAppLinks|GerehImportActivity|"
    r"watchChatQueues|TMessagesProj|mlmchat-core|GerehWidget|EXTRA_OPEN_SETTING|pendingSetting|:chat"
)
scan_roots = [APP / "src/main", APP / "build.gradle", ROOT / "settings.gradle"]
leftovers = []
for item in scan_roots:
    candidates = item.rglob("*") if item.is_dir() else [item]
    for path in candidates:
        if not path.is_file() or path.suffix.lower() not in (".kt", ".java", ".xml", ".gradle"):
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(content.splitlines(), 1):
            if forbidden.search(line):
                leftovers.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()[:160]}")
if leftovers:
    raise SystemExit("Messenger references remain:\n" + "\n".join(leftovers[:80]))
if (ROOT / "chat").exists() or (ROOT / "mlm-chat").exists():
    raise SystemExit("Messenger-only source directories remain")
settings = read("settings.gradle")
if "include ':app'" not in settings or "include ':bridge-integration'" not in settings or "TMessagesProj" in settings:
    raise SystemExit("Gradle settings must retain the app and integrated Bridge modules only")
app_gradle = read("app/build.gradle")
if "implementation project(':TMessagesProj')" in app_gradle:
    raise SystemExit("Telegram module dependency remains")
if "implementation project(':bridge-integration')" not in app_gradle:
    raise SystemExit("Integrated Bridge module dependency was lost")
if not (ROOT / "bridge-integration/src/main/AndroidManifest.xml").is_file():
    raise SystemExit("Integrated Bridge manifest was lost")
updater = read("app/src/main/java/com/mlmvpn/scanner/update/UpdateChecker.kt")
if 'private const val REPO = "Dumanboy/NexaVPN"' not in updater:
    raise SystemExit("NexaVPN updater is not pointed at the NexaVPN repository")
manifest = read("app/src/main/AndroidManifest.xml")
if manifest.count(".MyVpnService") != 1:
    raise SystemExit("Primary MLM VPN service declaration changed unexpectedly")
if jni.exists() and any(p.is_file() and (p.name == "libmlmchat.so" or p.name.startswith("libtmessages")) for p in jni.rglob("*")):
    raise SystemExit("Messenger JNI libraries remain")

# AARs are opaque Gradle inputs; inspect their archive member paths without modifying them.
for aar in (APP / "libs").glob("*.aar") if (APP / "libs").is_dir() else ():
    try:
        with zipfile.ZipFile(aar) as archive:
            members = archive.namelist()
    except (OSError, zipfile.BadZipFile) as exc:
        raise SystemExit(f"Cannot inspect Android library archive {aar.name}: {exc}")
    bad = [name for name in members if name.endswith("/libmlmchat.so") or "/libtmessages" in name]
    if bad:
        raise SystemExit(f"Messenger native library remains in {aar.name}: {', '.join(bad[:10])}")

for rel, section in (
    ("README.NEXAVPN.md", "\n## Android APK scope\n\nThis build excludes the embedded MLM CHAT / Telegram / Media3 messenger, its Rust chat core, widgets, services and Messenger-only native libraries. The MLM VPN app, VPN engines and integrated Bridge Mode remain included. Messenger support is deferred to a separate future build.\n"),
    ("NEXAVPN-MODIFICATIONS.md", "\n## Messenger exclusion — 2026-12-29\n\nThe build removes the Telegram/Media3 application module, Messenger process bootstrapping, chat-only services and widgets, chat import/deep-link hooks, and libtmessages / libmlmchat native libraries. The main VPN application module, VPN engines, Bridge integration and Android VPN permission flow remain in scope.\n"),
):
    path = ROOT / rel
    if path.is_file():
        data = path.read_text(encoding="utf-8")
        if "Messenger exclusion" not in data and "Android APK scope" not in data:
            path.write_text(data + section, encoding="utf-8", newline="\n")

print("NEXAVPN_NO_MESSENGER_STRIP_OK")
print("VPN app, VPN engines, native libraries and Bridge integration retained.")
print("Telegram/Media3, chat Rust core, Messenger widgets/services and Messenger JNI excluded.")
