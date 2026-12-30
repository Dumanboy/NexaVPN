#!/usr/bin/env python3
from pathlib import Path
import re, sys, xml.etree.ElementTree as ET
if len(sys.argv) != 2:
    raise SystemExit("usage: prepare-android-security.py <generated-app-root>")
root=Path(sys.argv[1])
gradle=root/"app/build.gradle"
manifest=root/"app/src/main/AndroidManifest.xml"
updater=root/"app/src/main/java/com/mlmvpn/scanner/update/UpdateChecker.kt"
netsec=root/"bridge-integration/src/main/res/xml/network_security_config.xml"
bridge_manifest=root/"bridge-integration/src/main/AndroidManifest.xml"
bridge_gradle=root/"bridge-integration/build.gradle"
for p in (gradle,manifest,updater,netsec,bridge_manifest,bridge_gradle):
    if not p.is_file(): raise SystemExit(f"required file missing: {p}")

g=gradle.read_text()
g,n=re.subn(r"(?m)^\s*targetSdk\s+34\s*$","        targetSdk 36",g,count=1)
if n!=1 and not re.search(r"(?m)^\s*targetSdk\s+36\s*$",g):
    raise SystemExit("could not safely set targetSdk 36")
g,n=re.subn(r"(?m)^\s*minSdk\s+\d+\s*$","        minSdk 24",g,count=1)
if n!=1 and not re.search(r"(?m)^\s*minSdk\s+24\s*$",g):
    raise SystemExit("could not safely set app minSdk 24")

bg=bridge_gradle.read_text()
bg,n=re.subn(r"(?m)^\s*minSdk\s+\d+\s*$","        minSdk 24",bg,count=1)
if n!=1 and not re.search(r"(?m)^\s*minSdk\s+24\s*$",bg):
    raise SystemExit("could not safely set Bridge minSdk 24")
bridge_gradle.write_text(bg)
if "// NexaVPN release signing" not in g:
    block=r'''
// NexaVPN release signing: requires protected CI keystore secrets.
if (project.hasProperty('nexavpnReleaseSign')) {
    def ksPath = System.getenv('NEXAVPN_KEYSTORE_PATH')
    def storePass = System.getenv('NEXAVPN_KEYSTORE_PASSWORD')
    def aliasName = System.getenv('NEXAVPN_KEY_ALIAS')
    def keyPass = System.getenv('NEXAVPN_KEY_PASSWORD')
    if ([ksPath, storePass, aliasName, keyPass].any { !it })
        throw new GradleException("NexaVPN release signing secrets are incomplete")
    android.signingConfigs.create('nexavpnRelease') {
        storeFile file(ksPath)
        storePassword storePass
        keyAlias aliasName
        keyPassword keyPass
    }
    android.buildTypes.release.signingConfig = android.signingConfigs.nexavpnRelease
}
'''
    anchor="// Distinct versionCode per split."
    if anchor not in g: raise SystemExit("Gradle signing insertion anchor missing")
    g=g.replace(anchor,block+"\n"+anchor,1)
gradle.write_text(g)

A="{http://schemas.android.com/apk/res/android}"
ET.register_namespace("android","http://schemas.android.com/apk/res/android")
ET.register_namespace("tools","http://schemas.android.com/tools")
tree=ET.parse(manifest); mr=tree.getroot()
# MobSF scans source manifests without reading Gradle's android.defaultConfig.
# Declare the same SDK values here so MobSF can verify the supported Android floor.
uses_sdk=mr.find("uses-sdk")
if uses_sdk is None:
    uses_sdk=ET.Element("uses-sdk")
    mr.insert(0,uses_sdk)
uses_sdk.set(A+"minSdkVersion","24")
uses_sdk.set(A+"targetSdkVersion","36")
for child in list(mr):
    if child.tag=="uses-permission" and child.get(A+"name")=="android.permission.REQUEST_INSTALL_PACKAGES":
        mr.remove(child)
apps=mr.findall("application")
if len(apps)!=1: raise SystemExit("expected one application in manifest")
app=apps[0]
app.set(A+"usesCleartextTraffic","false")
app.set(A+"networkSecurityConfig","@xml/network_security_config")
app.set(A+"allowBackup","false")

# Prevent exported activities from being reparented into an attacker-controlled task.
# An empty taskAffinity is the Android-recommended mitigation for StrandHogg task hijacking.
hardened=0
for activity in mr.iter("activity"):
    if activity.get(A+"exported","").lower()=="true":
        activity.set(A+"taskAffinity","")
        hardened+=1
tree.write(manifest,encoding="utf-8",xml_declaration=True)

bridge_tree=ET.parse(bridge_manifest)
bridge_root=bridge_tree.getroot()
bridge_uses_sdk=bridge_root.find("uses-sdk")
if bridge_uses_sdk is None:
    bridge_uses_sdk=ET.Element("uses-sdk")
    bridge_root.insert(0,bridge_uses_sdk)
bridge_uses_sdk.set(A+"minSdkVersion","24")
bridge_uses_sdk.set(A+"targetSdkVersion","36")
for activity in bridge_root.iter("activity"):
    if activity.get(A+"exported","").lower()=="true":
        activity.set(A+"taskAffinity","")
        hardened+=1
bridge_tree.write(bridge_manifest,encoding="utf-8",xml_declaration=True)
if hardened==0:
    raise SystemExit("no exported activities received taskAffinity hardening")
xml_dir=root/"app/src/main/res/xml"; xml_dir.mkdir(parents=True,exist_ok=True)
(xml_dir/"network_security_config.xml").write_bytes(netsec.read_bytes())

# Replace the MLM self-installer with a user-initiated visit to NexaVPN's official releases.
s=updater.read_text()
s=s.replace("                    maybeAutoDownload(context, info)",
            "                    // NexaVPN updates are initiated from the official release page.",1)
start=s.find("    suspend fun downloadAndInstall(")
end=s.find("\n    /** One download at a time:",start)
if start<0 or end<0: raise SystemExit("could not locate updater download/install method")
replacement='''    suspend fun downloadAndInstall(
        context: Context,
        info: UpdateInfo,
        onError: (String) -> Unit
    ) {
        withContext(Dispatchers.Main) {
            runCatching {
                context.startActivity(
                    Intent(Intent.ACTION_VIEW, Uri.parse("https://github.com/Dumanboy/NexaVPN/releases/latest"))
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                )
            }.onFailure { onError(it.message ?: "Could not open NexaVPN releases") }
        }
    }
'''
updater.write_text(s[:start]+replacement+s[end:])
print(f"NEXAVPN_ANDROID_SECURITY_BASELINE_APPLIED; exported activities hardened={hardened}")
