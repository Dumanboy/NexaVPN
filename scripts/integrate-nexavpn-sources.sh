#!/usr/bin/env bash
set -euo pipefail

MLM_SOURCE="${1:?usage: integrate-nexavpn-sources.sh MLM_SOURCE BRIDGE_SOURCE OUTPUT_DIR}"
BRIDGE_SOURCE="${2:?usage: integrate-nexavpn-sources.sh MLM_SOURCE BRIDGE_SOURCE OUTPUT_DIR}"
OUTPUT_DIR="${3:?usage: integrate-nexavpn-sources.sh MLM_SOURCE BRIDGE_SOURCE OUTPUT_DIR}"
MLM_COMMIT="fa64b25dd61237a3f6738f1494deb20cf756eee7"
BRIDGE_COMMIT="ff5f763169dd8e40029d47a37e4661fd29d884f4"

[[ "$(git -C "$MLM_SOURCE" rev-parse HEAD)" == "$MLM_COMMIT" ]] || { echo "MLM source pin mismatch" >&2; exit 10; }
[[ "$(git -C "$BRIDGE_SOURCE" rev-parse HEAD)" == "$BRIDGE_COMMIT" ]] || { echo "Bridge source pin mismatch" >&2; exit 11; }
[[ -f "$BRIDGE_SOURCE/app/libs/libbox-bg.aar" ]] || { echo "Missing repackaged Bridge libbox-bg.aar" >&2; exit 12; }
[[ -d "$BRIDGE_SOURCE/app/src/main/jniLibs/arm64-v8a" ]] || { echo "Missing staged Bridge native libraries" >&2; exit 13; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
rm -rf "$OUTPUT_DIR"
mkdir -p "$OUTPUT_DIR"
tar -C "$MLM_SOURCE" --exclude=.git -cf - . | tar -C "$OUTPUT_DIR" -xf -

MODULE="$OUTPUT_DIR/bridge-integration"
mkdir -p "$OUTPUT_DIR/upstream/Bridge-Android"
tar -C "$BRIDGE_SOURCE" --exclude=.git -cf - . | tar -C "$OUTPUT_DIR/upstream/Bridge-Android" -xf -
mkdir -p "$MODULE/src/main" "$MODULE/src/test" "$MODULE/src/androidTest" "$MODULE/libs" "$MODULE/legal"
cp -a "$BRIDGE_SOURCE/app/src/main/." "$MODULE/src/main/"
[[ ! -d "$BRIDGE_SOURCE/app/src/test" ]] || cp -a "$BRIDGE_SOURCE/app/src/test/." "$MODULE/src/test/"
[[ ! -d "$BRIDGE_SOURCE/app/src/androidTest" ]] || cp -a "$BRIDGE_SOURCE/app/src/androidTest/." "$MODULE/src/androidTest/"
rm -f "$MODULE/src/main/AndroidManifest.xml"
cp "$BRIDGE_SOURCE/app/libs/libbox-bg.aar" "$MODULE/libs/libbox-bg.aar"
cp "$BRIDGE_SOURCE/LICENSE" "$MODULE/legal/BRIDGE-GPL-3.0.txt"
cp "$BRIDGE_SOURCE/ADDITIONAL-TERMS.md" "$MODULE/legal/BRIDGE-ADDITIONAL-TERMS.md"

# Keep Bridge's standalone executables distinct from any same-named MLM native library.
python3 - "$MODULE/src/main" "$MODULE/src/main/jniLibs" <<'PY'
import pathlib, re, sys
root, jni = map(pathlib.Path, sys.argv[1:])
names = ('xray','aether','psiphon','free','hello','tor','lyrebird','fox','proton','lantern')
for abi_dir in list(jni.iterdir()) if jni.exists() else []:
    if abi_dir.name not in ('arm64-v8a','armeabi-v7a'):
        import shutil; shutil.rmtree(abi_dir)
        continue
    for name in names:
        src = abi_dir / f'lib{name}.so'
        if src.exists():
            src.rename(abi_dir / f'libnxb_{name}.so')
for p in root.rglob('*'):
    if p.is_file() and p.suffix.lower() in ('.kt','.java','.xml','.json','.txt','.properties'):
        try: s = p.read_text(encoding='utf-8')
        except UnicodeDecodeError: continue
        for name in names:
            s = s.replace(f'lib{name}.so', f'libnxb_{name}.so')
        p.write_text(s, encoding='utf-8')
PY

cat > "$MODULE/build.gradle" <<'GRADLE'
plugins {
    id 'com.android.library'
    id 'kotlin-android'
    id 'org.jetbrains.kotlin.plugin.compose'
}

android {
    namespace 'io.github.m4hdisa.bridge'
    compileSdk 36
    defaultConfig {
        minSdk 24
        testInstrumentationRunner 'androidx.test.runner.AndroidJUnitRunner'
        consumerProguardFiles 'consumer-rules.pro'
        buildConfigField 'int', 'VERSION_CODE', '52'
        buildConfigField 'String', 'VERSION_NAME', '"0.7.0-nexavpn"'
        buildConfigField 'String', 'APPLICATION_ID', '"app.nexavpn.mobile"'
    }
    buildFeatures { buildConfig true; compose true }
    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = '17'; freeCompilerArgs += ['-Xskip-metadata-version-check'] }
    packaging {
        jniLibs {
            useLegacyPackaging = true
            keepDebugSymbols += '**/libnxb_*.so'
        }
    }
}

dependencies {
    implementation files('libs/libbox-bg.aar')
    implementation 'androidx.appcompat:appcompat:1.7.1'
    implementation 'androidx.core:core-ktx:1.16.0'
    implementation 'androidx.activity:activity-compose:1.12.4'
    implementation platform('androidx.compose:compose-bom:2026.06.01')
    implementation 'androidx.compose.ui:ui'
    implementation 'androidx.compose.foundation:foundation'
    implementation 'androidx.compose.material3:material3'
    implementation 'androidx.webkit:webkit:1.12.1'
    implementation 'com.google.zxing:core:3.5.3'
    implementation('com.journeyapps:zxing-android-embedded:4.3.0') { transitive = false }
    implementation 'com.caverock:androidsvg-aar:1.4'

    testImplementation 'junit:junit:4.13.2'
    testImplementation 'org.json:json:20250517'
    testImplementation 'org.robolectric:robolectric:4.16.1'
    testImplementation 'io.github.takahirom.roborazzi:roborazzi:1.77.0'
    testImplementation 'io.github.takahirom.roborazzi:roborazzi-compose:1.77.0'
    testImplementation platform('androidx.compose:compose-bom:2026.06.01')
    testImplementation 'androidx.compose.ui:ui-test-junit4'
    debugImplementation 'androidx.compose.ui:ui-test-manifest'

    androidTestImplementation 'androidx.test:core:1.6.1'
    androidTestImplementation 'androidx.test:runner:1.6.2'
    androidTestImplementation 'androidx.test.ext:junit:1.2.1'
}
GRADLE
if [[ -f "$BRIDGE_SOURCE/app/proguard-rules.pro" ]]; then
  cp "$BRIDGE_SOURCE/app/proguard-rules.pro" "$MODULE/consumer-rules.pro"
else
  : > "$MODULE/consumer-rules.pro"
fi

# Merge Bridge's permissions, queries and components into a library manifest (no second launcher).
python3 - "$BRIDGE_SOURCE/app/src/main/AndroidManifest.xml" "$MODULE/src/main/AndroidManifest.xml" <<'PY'
import copy, sys, xml.etree.ElementTree as ET
src, dst = sys.argv[1:]
A='{http://schemas.android.com/apk/res/android}'
ET.register_namespace('android','http://schemas.android.com/apk/res/android')
root=ET.parse(src).getroot()
out=ET.Element('manifest')
application=None
for child in list(root):
    if child.tag == 'uses-permission' and child.get(A+'name') == 'android.permission.REQUEST_INSTALL_PACKAGES':
        continue
    if child.tag in ('uses-permission','uses-permission-sdk-23','uses-permission-sdk-m','uses-feature','queries'):
        out.append(copy.deepcopy(child))
    elif child.tag == 'application':
        application=ET.SubElement(out,'application')
        # Preserve Bridge's network policy and locale declarations without replacing NexaVPN's app/theme/icon.
        for attr in ('allowBackup','networkSecurityConfig','supportsRtl','localeConfig'):
            if child.get(A+attr) is not None:
                application.set(A+attr,child.get(A+attr))
        for item0 in list(child):
            if item0.tag not in ('activity','service','provider','receiver','meta-data'):
                continue
            item=copy.deepcopy(item0)
            if item.tag == 'activity' and item.get(A+'name') == '.MainActivity':
                item.set(A+'label','@string/bridge_entry_name')
                item.set(A+'theme','@style/Theme.Bridge')
                item.attrib.pop(A+'icon',None)
                for fil in list(item.findall('intent-filter')):
                    for entry in list(fil):
                        if (entry.tag=='action' and entry.get(A+'name')=='android.intent.action.MAIN') or (entry.tag=='category' and entry.get(A+'name')=='android.intent.category.LAUNCHER'):
                            fil.remove(entry)
                    if not list(fil): item.remove(fil)
            application.append(item)
if application is None:
    raise SystemExit('Bridge source manifest has no application element')
ET.ElementTree(out).write(dst,encoding='utf-8',xml_declaration=True)
PY

cat > "$MODULE/src/main/java/io/github/m4hdisa/bridge/NexaVpnBridgeHooks.kt" <<'KOTLIN'
package io.github.m4hdisa.bridge

/** Cross-module VPN lifecycle hooks; the Bridge library never depends on the MLM app module. */
object NexaVpnBridgeHooks {
    @Volatile var stopMlmTunnels: (() -> Unit)? = null
    @Volatile var isMlmTunnelUp: (() -> Boolean)? = null
}
KOTLIN

cat > "$MODULE/src/main/java/io/github/m4hdisa/bridge/NexaVpnBridgeBootstrap.kt" <<'KOTLIN'
package io.github.m4hdisa.bridge

import android.content.Context
import android.os.Build
import io.nekohasekai.libbox.Libbox
import io.nekohasekai.libbox.SetupOptions
import java.io.File

/** Initializes the embedded sing-box runtime under the NexaVPN application process. */
object NexaVpnBridgeBootstrap {
    @Volatile private var initialized = false
    @Synchronized fun initialize(context: Context) {
        if (initialized) return
        val app = context.applicationContext
        val working = File(app.filesDir, "working").apply { mkdirs() }
        Libbox.setup(SetupOptions().also {
            it.basePath = app.filesDir.path
            it.workingPath = working.path
            it.tempPath = app.cacheDir.path
            it.fixAndroidStack = BuildConfig.DEBUG ||
                Build.VERSION.SDK_INT == Build.VERSION_CODES.N ||
                Build.VERSION.SDK_INT == Build.VERSION_CODES.N_MR1 || Build.VERSION.SDK_INT >= Build.VERSION_CODES.P
            it.logMaxLines = 3000
            it.debug = BuildConfig.DEBUG
            it.crashReportSource = "NexaVPN Bridge Mode"
            it.appVersion = BuildConfig.VERSION_CODE.toString()
            it.appMarketingVersion = BuildConfig.VERSION_NAME
        })
        initialized = true
    }
}
KOTLIN
mkdir -p "$MODULE/src/main/res/values"
cat > "$MODULE/src/main/res/values/nexavpn_merge.xml" <<'XML'
<resources>
    <string name="bridge_entry_name">NexaVPN Bridge Mode</string>
</resources>
XML

# Resolve the two upstream FileProvider declarations to NexaVPN's single provider authority.
python3 - "$OUTPUT_DIR/app/src/main/AndroidManifest.xml" <<'PY'
import sys, xml.etree.ElementTree as ET
p=sys.argv[1]
A='{http://schemas.android.com/apk/res/android}'
T='{http://schemas.android.com/tools}'
ET.register_namespace('android','http://schemas.android.com/apk/res/android')
ET.register_namespace('tools','http://schemas.android.com/tools')
tree=ET.parse(p)
for provider in tree.getroot().iter('provider'):
    if provider.get(A+'name','').endswith('FileProvider'):
        provider.set(T+'replace','android:authorities')
        for meta in provider.findall('meta-data'):
            if meta.get(A+'name') == 'android.support.FILE_PROVIDER_PATHS':
                meta.set(T+'replace','android:resource')
tree.write(p,encoding='utf-8',xml_declaration=True)
PY

# Main app branding and module inclusion; keep upstream Kotlin package namespaces intact.
python3 - "$OUTPUT_DIR/app/build.gradle" "$OUTPUT_DIR/settings.gradle" "$OUTPUT_DIR/app/src/main/java/com/mlmvpn/scanner/data/VpnSwitch.kt" "$OUTPUT_DIR/app/src/main/java/com/mlmvpn/scanner/utils/SafeStart.kt" "$MODULE/src/main/java/io/github/m4hdisa/bridge/BridgeVpnService.kt" "$MODULE/src/main/java/io/github/m4hdisa/bridge/MainActivity.kt" "$MODULE/src/main/java/io/github/m4hdisa/bridge/ui/OtherScreens.kt" "$OUTPUT_DIR/app/src/main/java/com/mlmvpn/scanner/MainActivity.kt" "$OUTPUT_DIR/app/src/main/java/com/mlmvpn/scanner/MlmApp.kt" <<'PY'
import pathlib, re, sys
app_gradle, settings, vpn_switch, safe_start, bridge_service, bridge_activity, bridge_screens, mlm_main, mlm_app = map(pathlib.Path, sys.argv[1:])

s=app_gradle.read_text()
s=s.replace('applicationId "com.mlmvpn.scanner"','applicationId "app.nexavpn.mobile"')
s=s.replace('versionCode 81','versionCode 82')
s=s.replace('versionName "1.2.45"','versionName "1.0.0"')
s=s.replace('"mlmvpn-${variant.versionName}-${abi ?: \'universal\'}-${variant.buildType.name}.apk"','"nexavpn-${variant.versionName}-${abi ?: \'universal\'}-${variant.buildType.name}.apk"')

# Configure a real protected NexaVPN signing key when CI supplies it. Without all four
# secrets the workflow deliberately falls back to the upstream debug/test signing path.
if "nexavpnRelease" not in s:
    signing = """
    signingConfigs {
        if (project.hasProperty('nexavpnReleaseSign')) {
            nexavpnRelease {
                storeFile file(System.getenv('NEXAVPN_KEYSTORE_PATH'))
                storePassword System.getenv('NEXAVPN_KEYSTORE_PASSWORD')
                keyAlias System.getenv('NEXAVPN_KEY_ALIAS')
                keyPassword System.getenv('NEXAVPN_KEY_PASSWORD')
            }
        }
    }

"""
    if "android {\n" not in s:
        raise SystemExit('Could not locate android block for NexaVPN release signing')
    s=s.replace("android {\n", "android {\n"+signing, 1)
    debug_sign = """            if (project.hasProperty('mlmTestSign')) {
                signingConfig signingConfigs.debug
            }"""
    release_sign = """            if (project.hasProperty('nexavpnReleaseSign')) {
                signingConfig signingConfigs.nexavpnRelease
            } else if (project.hasProperty('mlmTestSign')) {
                signingConfig signingConfigs.debug
            }"""
    if s.count(debug_sign) != 1:
        raise SystemExit('Could not locate exact release signing fallback block')
    s=s.replace(debug_sign, release_sign, 1)

if "implementation project(':bridge-integration')" not in s:
    s=s.replace('dependencies {','dependencies {\n    implementation project(\':bridge-integration\')',1)
app_gradle.write_text(s)

s=settings.read_text()
if "include ':bridge-integration'" not in s:
    s += "\ninclude ':bridge-integration'\n"
s=s.replace('rootProject.name = "ip scanner"','rootProject.name = "NexaVPN"')
settings.write_text(s)

# MLM owns the primary VPN manager; extend it with a coordinated Bridge stop path.
s=vpn_switch.read_text()
s=s.replace('''    fun isUp(context: Context): Boolean =
        MyVpnService.isRunning || TunnelStatus.isActive() ||
            com.mlmvpn.scanner.openvpn.OpenVpnRuntime.connection.value.active || ownVpnUp(context)''', '''    fun isMlmUp(context: Context): Boolean =
        MyVpnService.isRunning || TunnelStatus.isActive() ||
            com.mlmvpn.scanner.openvpn.OpenVpnRuntime.connection.value.active || ownVpnUp(context) || engineBusy()

    fun isUp(context: Context): Boolean = isMlmUp(context) || runCatching {
        io.github.m4hdisa.bridge.VpnState.status != io.github.m4hdisa.bridge.VpnState.Status.Stopped
    }.getOrDefault(false)''')
s=s.replace('''    fun stopAll(context: Context) {
        val app = context.applicationContext
        runCatching {''','''    fun stopAll(context: Context) {
        val app = context.applicationContext
        runCatching { io.github.m4hdisa.bridge.BridgeVpnService.stopForNexaVpn(app) }
        stopMlmOnly(app)
    }

    /** Stops MLM-owned engines only; Bridge uses this before claiming Android's VPN slot. */
    fun stopMlmOnly(context: Context) {
        val app = context.applicationContext
        runCatching {''',1)
if 'fun stopMlmOnly(' not in s or 'fun isMlmUp(' not in s:
    raise SystemExit('VpnSwitch lifecycle integration did not apply')
vpn_switch.write_text(s)

# Register app-owned callbacks in the primary process; the library module has no reverse dependency.
s=mlm_app.read_text()
needle='''        val mainProcess = currentProcess == packageName
'''
repl=needle+'''        if (mainProcess) {
            io.github.m4hdisa.bridge.NexaVpnBridgeHooks.stopMlmTunnels = { com.mlmvpn.scanner.data.VpnSwitch.stopMlmOnly(this) }
            io.github.m4hdisa.bridge.NexaVpnBridgeHooks.isMlmTunnelUp = { com.mlmvpn.scanner.data.VpnSwitch.isMlmUp(this) }
        }
'''
if needle not in s: raise SystemExit('MlmApp main-process hook point not found')
s=s.replace(needle,repl,1)
mlm_app.write_text(s)

# Any ordinary MLM VpnService start asks Bridge to release its tunnel before the new service starts.
s=safe_start.read_text()
old = """    fun service(ctx: Context, intent: Intent): Boolean = try {
        ctx.startService(intent)
        true
    } catch (e: IllegalStateException) {
        deliver(intent, e)
    } catch (e: SecurityException) {
        Log.w(TAG, "start refused: ${e.javaClass.simpleName}")
        false
    } catch (e: RuntimeException) {
        // DeadSystemRuntimeException: the system server is restarting (crash #730). Nothing can
        // be started now, and the app must not die for it.
        Log.w(TAG, "start failed: ${e.javaClass.simpleName}")
        false
    }
"""
new = """    fun service(ctx: Context, intent: Intent): Boolean {
        val target = intent.component?.className.orEmpty()
        val vpnService = target.endsWith("VpnService") && !target.contains("io.github.m4hdisa.bridge")
        val action = intent.action.orEmpty().uppercase()
        val isStop = action.contains("STOP") || action.contains("DISCONNECT") || action.contains("CANCEL")
        val bridgeActive = runCatching {
            io.github.m4hdisa.bridge.VpnState.status != io.github.m4hdisa.bridge.VpnState.Status.Stopped
        }.getOrDefault(false)
        if (vpnService && !isStop && bridgeActive) {
            val app = ctx.applicationContext
            io.github.m4hdisa.bridge.BridgeVpnService.stopForNexaVpn(app)
            Thread({
                val deadline = android.os.SystemClock.elapsedRealtime() + 10_000L
                while (runCatching {
                    io.github.m4hdisa.bridge.VpnState.status != io.github.m4hdisa.bridge.VpnState.Status.Stopped
                }.getOrDefault(false) && android.os.SystemClock.elapsedRealtime() < deadline) Thread.sleep(100)
                val stillActive = runCatching {
                    io.github.m4hdisa.bridge.VpnState.status != io.github.m4hdisa.bridge.VpnState.Status.Stopped
                }.getOrDefault(false)
                if (stillActive) {
                    Log.e(TAG, "VPN handoff refused: Bridge did not release its tunnel")
                    return@Thread
                }
                startNow(app, intent)
            }, "NexaVPN-VPN-handoff").start()
            return true
        }
        return startNow(ctx, intent)
    }

    private fun startNow(ctx: Context, intent: Intent): Boolean = try {
        ctx.startService(intent)
        true
    } catch (e: IllegalStateException) {
        deliver(intent, e)
    } catch (e: SecurityException) {
        Log.w(TAG, "start refused: ${e.javaClass.simpleName}")
        false
    } catch (e: RuntimeException) {
        // The system server may be restarting; keep this failure contained.
        Log.w(TAG, "start failed: ${e.javaClass.simpleName}")
        false
    }
"""
if old not in s:
    raise SystemExit('Could not locate exact SafeStart.service body')
s=s.replace(old,new,1)
safe_start.write_text(s)

# Bridge's own service uses a teardown callback and waits for all MLM VPN engines to stop.
s=bridge_service.read_text()
s=s.replace('''class BridgeVpnService : VpnService(), PlatformInterface, CommandServerHandler {
''','''class BridgeVpnService : VpnService(), PlatformInterface, CommandServerHandler {
    override fun onCreate() {
        super.onCreate()
        NexaVpnBridgeBootstrap.initialize(this)
        liveInstance = this
    }

    override fun onDestroy() {
        if (liveInstance === this) liveInstance = null
        super.onDestroy()
    }
''',1)
s=s.replace('''        KeepUp.ended(this)
        stopping = false
        recovery = WarpRecovery()
        VpnState.set(VpnState.Status.Starting)''','''        NexaVpnBridgeHooks.stopMlmTunnels?.invoke()
        KeepUp.ended(this)
        stopping = false
        recovery = WarpRecovery()
        VpnState.set(VpnState.Status.Starting)''',1)
s=s.replace('''        Thread { startVpn(again = keepLogs) }.start()
        return START_STICKY''','''        Thread {
            val deadline = SystemClock.elapsedRealtime() + 10_000L
            while ((NexaVpnBridgeHooks.isMlmTunnelUp?.invoke() == true) && SystemClock.elapsedRealtime() < deadline) Thread.sleep(100)
            if ((NexaVpnBridgeHooks.isMlmTunnelUp?.invoke() == true)) {
                Log.e(TAG, "Refusing Bridge TUN start: an MLM tunnel is still active")
                VpnState.set(VpnState.Status.Stopped)
                stopSelf()
                return@Thread
            }
            startVpn(again = keepLogs)
        }.start()
        return START_STICKY''',1)
# Recovery after Android kills the process follows the same arbiter.
s=s.replace('''        Thread { startVpn(again = true) }.start()
        return START_STICKY''','''        NexaVpnBridgeHooks.stopMlmTunnels?.invoke()
        Thread {
            val deadline = SystemClock.elapsedRealtime() + 10_000L
            while ((NexaVpnBridgeHooks.isMlmTunnelUp?.invoke() == true) && SystemClock.elapsedRealtime() < deadline) Thread.sleep(100)
            if ((NexaVpnBridgeHooks.isMlmTunnelUp?.invoke() == true)) {
                VpnState.set(VpnState.Status.Stopped)
                stopSelf()
                return@Thread
            }
            startVpn(again = true)
        }.start()
        return START_STICKY''',1)
# Companion bridge stop hook, used by MLM's service arbiter.
s=s.replace('''    companion object {
        const val ACTION_STOP''','''    companion object {
        @Volatile private var liveInstance: BridgeVpnService? = null

        fun stopForNexaVpn(context: android.content.Context) {
            val active = runCatching { VpnState.status != VpnState.Status.Stopped }.getOrDefault(false)
            if (!active) return
            val live = liveInstance
            if (live != null) live.stopVpn()
            else runCatching { context.startService(Intent(context, BridgeVpnService::class.java).setAction(ACTION_STOP)) }
        }

        const val ACTION_STOP''',1)
if 'NexaVpnBridgeBootstrap.initialize(this)' not in s or 'fun stopForNexaVpn(' not in s or 'NexaVpnBridgeHooks.stopMlmTunnels?.invoke()' not in s or 'NexaVpnBridgeHooks.isMlmTunnelUp?.invoke()' not in s:
    raise SystemExit('Bridge VPN service lifecycle gate did not apply')
bridge_service.write_text(s)

# Bridge Activity is now an embedded destination, not a second self-updating app.
s=bridge_activity.read_text()
s=s.replace('''        super.onCreate(savedInstanceState)
        savedInstanceState?.getString(PAGE)''','''        super.onCreate(savedInstanceState)
        NexaVpnBridgeBootstrap.initialize(this)
        savedInstanceState?.getString(PAGE)''',1)
s=s.replace('            model.checkForUpdate()\n','            // NexaVPN controls releases; the standalone Bridge updater is disabled in this derivative.\n')
bridge_activity.write_text(s)

# Keep Bridge's required attribution at the same prominence as the NexaVPN product name.
s=bridge_screens.read_text()
credits_anchor='''                SettingsSheet.Credits -> {
                    Text(stringResource(R.string.version, BuildConfig.VERSION_NAME), style = MaterialTheme.typography.titleLarge, modifier = Modifier.padding(bottom = 8.dp))
'''
credits_replacement='''                SettingsSheet.Credits -> {
                    Text(
                        "Based on Bridge by m4hdisa: https://github.com/m4hdisa/Bridge-Android",
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                        modifier = Modifier.padding(bottom = 16.dp)
                    )
                    Text(stringResource(R.string.version, BuildConfig.VERSION_NAME), style = MaterialTheme.typography.titleLarge, modifier = Modifier.padding(bottom = 8.dp))
'''
if credits_anchor not in s: raise SystemExit('Could not locate Bridge credits sheet heading')
s=s.replace(credits_anchor,credits_replacement,1)
needle='''                    Text(stringResource(R.string.credits), style = MaterialTheme.typography.bodySmall)
'''
repl=needle+'''                    Spacer(Modifier.height(6.dp))
                    Text("MLM VPN source: https://github.com/mlmvpn/mlmvpn_android", style = MaterialTheme.typography.bodySmall)
'''
if needle not in s: raise SystemExit('Could not locate Bridge credits sheet content')
s=s.replace(needle,repl,1)
# Remove Bridge's upstream-app update action; NexaVPN is the only release channel.
start=s.find('''                val update = model.update
                LinkRow(
                    Icons.Download,''')
if start>=0:
    end=s.find('''                ) { model.openUpdate() }''',start)
    if end<0: raise SystemExit('Could not find end of Bridge update LinkRow')
    end += len('''                ) { model.openUpdate() }''')
    s=s[:start]+'''                // Upstream Bridge self-updates are intentionally replaced by NexaVPN releases.
'''+s[end:]
bridge_screens.write_text(s)

# Add a single entry point from NexaVPN into Bridge Mode.
s=mlm_main.read_text()
for imp in ('import androidx.compose.foundation.layout.padding', 'import androidx.compose.ui.unit.dp'):
    if imp not in s:
        s=s.replace('import androidx.compose.ui.Modifier', 'import androidx.compose.ui.Modifier\n'+imp, 1)
needle='''                            com.mlmvpn.scanner.ui.AppScreen()
                            if (!splashDone.value) {'''
repl='''                            com.mlmvpn.scanner.ui.AppScreen()
                            if (splashDone.value) {
                                androidx.compose.material3.FloatingActionButton(
                                    onClick = {
                                        startActivity(android.content.Intent(this@MainActivity, io.github.m4hdisa.bridge.MainActivity::class.java))
                                    },
                                    modifier = Modifier.align(androidx.compose.ui.Alignment.BottomEnd).padding(16.dp)
                                ) { androidx.compose.material3.Text(getString(R.string.nexavpn_bridge_mode)) }
                            }
                            if (!splashDone.value) {'''
if needle not in s: raise SystemExit('Could not find NexaVPN main Compose content')
mlm_main.write_text(s.replace(needle,repl,1))
PY

# Generate a distinct NexaVPN icon and install it as the sole launcher artwork.
mkdir -p "$OUTPUT_DIR/app/src/main/res/drawable"
cat > "$OUTPUT_DIR/app/src/main/res/drawable/nexavpn_launcher.xml" <<'XML'
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#101827" android:pathData="M0,0h108v108h-108z" />
    <path android:fillColor="#20C997" android:pathData="M54,10 L91,24 L88,60 C86,78 72,92 54,100 C36,92 22,78 20,60 L17,24 Z" />
    <path android:fillColor="#101827" android:pathData="M34,72 L34,35 L45,35 L66,60 L66,35 L76,35 L76,73 L65,73 L44,49 L44,73 Z" />
</vector>
XML
python3 - "$OUTPUT_DIR/app/src/main/AndroidManifest.xml" <<'PY'
import sys, xml.etree.ElementTree as ET
p=sys.argv[1]; a='{http://schemas.android.com/apk/res/android}'
t=ET.parse(p)
for app in t.getroot().findall('application'):
    app.set(a+'icon','@drawable/nexavpn_launcher')
    app.set(a+'roundIcon','@drawable/nexavpn_launcher')
    app.set(a+'banner','@drawable/nexavpn_launcher')
    # Bridge's upstream app explicitly disables Android cloud/device backup; keep that security setting.
    app.set(a+'allowBackup','false')
t.write(p,encoding='utf-8',xml_declaration=True)
PY

python3 - "$OUTPUT_DIR/app/src/main/res" <<'PY'
import pathlib, re, sys
root=pathlib.Path(sys.argv[1]); count=0
for p in root.glob('values*/strings.xml'):
    s=p.read_text(errors='replace')
    s,n=re.subn(r'(<string\s+name="app_name"[^>]*>).*?(</string>)',r'\1NexaVPN\2',s,count=1,flags=re.S)
    if n: count+=1
    if '<string name="nexavpn_bridge_mode">' not in s:
        d=p.parent.name
        if d=='values-fa': label='حالت Bridge'
        elif d=='values-ru': label='Режим Bridge'
        elif d.startswith('values-zh'): label='Bridge 模式'
        else: label='Bridge Mode'
        s=s.replace('</resources>',f'    <string name="nexavpn_bridge_mode">{label}</string>\n</resources>')
    p.write_text(s)
if count==0: raise SystemExit('Could not find app_name resources')
PY

# Preserve reproducible integration material and all mandatory notices in the merged source archive.
mkdir -p "$OUTPUT_DIR/scripts/nexavpn" "$OUTPUT_DIR/legal"

# The pinned MLM base deleted scripts/, while app/build.gradle still requires this worker builder.
# Restore the exact file from the pinned parent commit and verify its Git blob hash before Gradle.
WORKER_BUILDER="$OUTPUT_DIR/scripts/build-studio-worker.js"
curl -fsSL --retry 5 --retry-all-errors --retry-delay 3 \
  "https://raw.githubusercontent.com/mlmvpn/mlmvpn_android/33979d4df12e43085fb1b13457e8b98291dab6a2/scripts/build-studio-worker.js" -o "$WORKER_BUILDER"
EXPECTED_WORKER_BUILDER_BLOB="d8561d9ea88187be4efcbb589bd15d45a84febb0"
ACTUAL_WORKER_BUILDER_BLOB="$(git hash-object "$WORKER_BUILDER")"
if [[ "$ACTUAL_WORKER_BUILDER_BLOB" != "$EXPECTED_WORKER_BUILDER_BLOB" ]]; then
  echo "Pinned MLM worker builder hash mismatch." >&2
  echo "Expected: $EXPECTED_WORKER_BUILDER_BLOB" >&2
  echo "Actual:   $ACTUAL_WORKER_BUILDER_BLOB" >&2
  exit 22
fi
echo "Restored pinned MLM worker builder ($ACTUAL_WORKER_BUILDER_BLOB)"

# The same pinned worker check also executes this real-SQLite regression suite during preBuild.
WORKER_TEST="$OUTPUT_DIR/scripts/test-studio-worker.mjs"
curl -fsSL --retry 5 --retry-all-errors --retry-delay 3 \
  "https://raw.githubusercontent.com/mlmvpn/mlmvpn_android/33979d4df12e43085fb1b13457e8b98291dab6a2/scripts/test-studio-worker.mjs" -o "$WORKER_TEST"
EXPECTED_WORKER_TEST_BLOB="7398f87bbda8edec4bbb279b52208e0d2e8116cd"
ACTUAL_WORKER_TEST_BLOB="$(git hash-object "$WORKER_TEST")"
if [[ "$ACTUAL_WORKER_TEST_BLOB" != "$EXPECTED_WORKER_TEST_BLOB" ]]; then
  echo "Pinned MLM worker test hash mismatch." >&2
  echo "Expected: $EXPECTED_WORKER_TEST_BLOB" >&2
  echo "Actual:   $ACTUAL_WORKER_TEST_BLOB" >&2
  exit 23
fi
echo "Restored pinned MLM worker test ($ACTUAL_WORKER_TEST_BLOB)"

cp "$SCRIPT_DIR/integrate-nexavpn-sources.sh" "$OUTPUT_DIR/scripts/"
[[ ! -f "$REPO_ROOT/scripts/nexavpn/repackage-psiphon-aar.py" ]] || cp "$REPO_ROOT/scripts/nexavpn/repackage-psiphon-aar.py" "$OUTPUT_DIR/scripts/nexavpn/"
[[ ! -f "$REPO_ROOT/scripts/nexavpn/repackage-gomobile-aar.sh" ]] || cp "$REPO_ROOT/scripts/nexavpn/repackage-gomobile-aar.sh" "$OUTPUT_DIR/scripts/nexavpn/"
[[ ! -f "$REPO_ROOT/scripts/nexavpn/repackage-psiphon-upstream.py" ]] || cp "$REPO_ROOT/scripts/nexavpn/repackage-psiphon-upstream.py" "$OUTPUT_DIR/scripts/nexavpn/"
[[ ! -f "$REPO_ROOT/scripts/nexavpn/repackage-libbox-upstream.py" ]] || cp "$REPO_ROOT/scripts/nexavpn/repackage-libbox-upstream.py" "$OUTPUT_DIR/scripts/nexavpn/"
cp "$BRIDGE_SOURCE/ADDITIONAL-TERMS.md" "$OUTPUT_DIR/legal/BRIDGE-ADDITIONAL-TERMS.md"
cp "$BRIDGE_SOURCE/LICENSE" "$OUTPUT_DIR/legal/BRIDGE-GPL-3.0.txt"
cp "$MLM_SOURCE/LICENSE" "$OUTPUT_DIR/legal/MLM-GPL-3.0.txt"
[[ ! -f "$REPO_ROOT/legal/NOTICE.md" ]] || cp "$REPO_ROOT/legal/NOTICE.md" "$OUTPUT_DIR/legal/NexaVPN-NOTICE.md"

cat > "$OUTPUT_DIR/README.NEXAVPN.md" <<'MD'
# Based on Bridge by m4hdisa: https://github.com/m4hdisa/Bridge-Android

# NexaVPN — merged Android application

This combined Android app is a modified version of Bridge and MLM VPN, integrated into one NexaVPN package.
It is not the official Bridge app, and Bridge is not claimed as original NexaVPN work.
MLM VPN remains the primary application; Bridge Android is included as an embedded Bridge Mode feature in
the same package, launcher icon and APK. The Bridge standalone updater and second launcher entry are removed.

MLM VPN source: https://github.com/mlmvpn/mlmvpn_android
Bridge Android source: https://github.com/m4hdisa/Bridge-Android

VPN lifecycle coordination requests the active engine to stop before the other engine claims Android's
VPN slot, and refuses a Bridge start if an MLM-owned tunnel remains active after the stop window.
This derivative is not an official release of either upstream project. It is GPL-derived; retain all
upstream license and additional attribution conditions when changing or redistributing it.
MD
# Mark modified upstream files with the date and the nature of the changes.
python3 - "$OUTPUT_DIR" <<'PY'
import pathlib, sys
root=pathlib.Path(sys.argv[1])
kt_files=[
 'app/src/main/java/com/mlmvpn/scanner/MainActivity.kt',
 'app/src/main/java/com/mlmvpn/scanner/data/VpnSwitch.kt',
 'app/src/main/java/com/mlmvpn/scanner/utils/SafeStart.kt',
 'bridge-integration/src/main/java/io/github/m4hdisa/bridge/BridgeVpnService.kt',
 'bridge-integration/src/main/java/io/github/m4hdisa/bridge/MainActivity.kt',
 'bridge-integration/src/main/java/io/github/m4hdisa/bridge/ui/OtherScreens.kt',
]
kt_header='/*\n * NexaVPN modification: 2026-12-29.\n * Adapted for the combined NexaVPN application. See NEXAVPN-MODIFICATIONS.md and legal/.\n */\n'
for rel in kt_files:
 p=root/rel
 if not p.is_file(): raise SystemExit('missing modified source: '+rel)
 s=p.read_text()
 if not s.startswith('/*\n * NexaVPN modification:'):
  p.write_text(kt_header+s)
for rel in ('app/build.gradle','settings.gradle','bridge-integration/build.gradle'):
 p=root/rel; s=p.read_text()
 if not s.startswith('// NexaVPN modification:'):
  p.write_text('// NexaVPN modification: 2026-12-29; combined product integration.\n'+s)
for rel in ('app/src/main/AndroidManifest.xml','bridge-integration/src/main/AndroidManifest.xml'):
 p=root/rel; s=p.read_text()
 if 'NexaVPN modification: 2026-12-29' not in s:
  s=s.replace('<manifest', '<!-- NexaVPN modification: 2026-12-29; see NEXAVPN-MODIFICATIONS.md. -->\n<manifest', 1)
  p.write_text(s)
PY

cat > "$OUTPUT_DIR/NEXAVPN-MODIFICATIONS.md" <<'MD'
# NexaVPN integration modifications — 2026-12-29

The complete MLMVPN source tree is retained at the root of this archive. The complete pinned
Bridge-Android repository is retained under `upstream/Bridge-Android`. Its buildable Android
library module, including `src/main`, unit tests and instrumentation tests, is generated at
`bridge-integration/`.

Modified upstream Kotlin and Gradle files carry in-file modification notices. Integration changes:

- add one NexaVPN Bridge Mode entry to the MLM home screen;
- coordinate `VpnSwitch` and `SafeStart` so both engine families request tunnel teardown and wait
  for the previous VPN to release Android's VPN slot before a handoff;
- initialize Bridge's libbox runtime from the embedded activity/service;
- remove Bridge's second launcher activity and disable its separate-app updater;
- namespace Bridge standalone native executable filenames to avoid conflicts with MLM native files;
- set NexaVPN's application ID, label, version and original launcher artwork;
- show both upstream attributions in the in-app About/Licences screen.

The `libbox` and Psiphon gomobile AARs use isolated `bg` and `pg` Go runtime namespaces so their
`go.Seq` classes and `libgojni.so` symbols cannot collide with Xray's runtime. The generated APK has
one launcher package and uses Android's standard user VPN-consent dialog.

## Native binary provenance note

The pinned MLM source repository does not track every native binary required by its existing engines.
The build workflow fetches the legacy MLM 1.2.45 native bundle from the Appteka mirror only at two
fixed listing IDs and accepts the APKs only when their SHA-256 values match those recorded in the
workflow. This is a fixed-hash binary fallback, not an upstream signed GitHub release. The extracted
native components are included in this archive. This is not yet a completely source-reproducible build:
the corresponding build source and verified provenance for those upstream native components remain
an upstream gap.

The gomobile namespace-repackaging helper is adapted from `Vauth/mlmvpn_free` at commit
`50a2f8eb63ec76ab6b5e02c2a2d07ea20ad114aa`; the pinned source file and its hash verification are
retained in `scripts/nexavpn/`.
MD

cat > "$OUTPUT_DIR/sources.lock.json" <<JSON
{
  "product": "NexaVPN",
  "android_base": {"repository": "https://github.com/mlmvpn/mlmvpn_android", "commit": "$MLM_COMMIT"},
  "embedded_bridge": {"repository": "https://github.com/m4hdisa/Bridge-Android", "commit": "$BRIDGE_COMMIT"},
  "libbox_runtime_namespace": "bg",
  "bridge_native_library_prefix": "libnxb_",
  "application_id": "app.nexavpn.mobile",
  "version": "1.0.0"
}
JSON

# Basic structural assertions; Android's manifest merger and Gradle compile remain the authoritative checks.
[[ -s "$MODULE/libs/libbox-bg.aar" ]]
[[ -f "$MODULE/src/main/java/io/github/m4hdisa/bridge/BridgeVpnService.kt" ]]
[[ -f "$MODULE/src/main/AndroidManifest.xml" ]]
[[ -f "$OUTPUT_DIR/app/src/main/java/com/mlmvpn/scanner/MlmApp.kt" ]]
grep -q "include ':bridge-integration'" "$OUTPUT_DIR/settings.gradle"
grep -q "implementation project(':bridge-integration')" "$OUTPUT_DIR/app/build.gradle"
! grep -q 'android.intent.category.LAUNCHER' "$MODULE/src/main/AndroidManifest.xml"
printf '\nNexaVPN integration source tree created at %s\n' "$OUTPUT_DIR"
