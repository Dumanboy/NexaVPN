#!/usr/bin/env python3
from pathlib import Path
import sys, xml.etree.ElementTree as ET
if len(sys.argv)!=3: raise SystemExit("usage: audit-android-manifest.py <manifest> <gradle>")
A="{http://schemas.android.com/apk/res/android}"
root=ET.parse(sys.argv[1]).getroot()
perms={x.get(A+"name","") for x in root.findall("uses-permission")}
app=root.find("application")
gradle=Path(sys.argv[2]).read_text()
if not app: raise SystemExit("FAIL: application element missing")
project_root=Path(sys.argv[1]).parents[3]
bridge_manifest=project_root/"bridge-integration/src/main/AndroidManifest.xml"
bridge_gradle=project_root/"bridge-integration/build.gradle"
for manifest_path in (Path(sys.argv[1]), bridge_manifest):
    if not manifest_path.is_file():
        raise SystemExit(f"FAIL: required manifest missing: {manifest_path}")
    manifest_root=ET.parse(manifest_path).getroot()
    for activity in manifest_root.iter("activity"):
        if activity.get(A+"exported","").lower()=="true" and activity.get(A+"taskAffinity")!="":
            raise SystemExit(f"FAIL: exported activity lacks empty taskAffinity: {manifest_path}::{activity.get(A+'name','<unnamed>')}")
if "targetSdk 36" not in gradle: raise SystemExit("FAIL: targetSdk must be 36")
if "minSdk 29" not in gradle: raise SystemExit("FAIL: app minSdk must be 29")
if not bridge_gradle.is_file() or "minSdk 29" not in bridge_gradle.read_text():
    raise SystemExit("FAIL: Bridge module minSdk must be 29")
for manifest_path in (Path(sys.argv[1]), bridge_manifest):
    sdk=ET.parse(manifest_path).getroot().find("uses-sdk")
    if sdk is None or sdk.get(A+"minSdkVersion")!="29":
        raise SystemExit(f"FAIL: minSdkVersion must be 29 in {manifest_path}")
if "android.permission.REQUEST_INSTALL_PACKAGES" in perms: raise SystemExit("FAIL: REQUEST_INSTALL_PACKAGES remains")
if app.get(A+"usesCleartextTraffic","").lower()!="false": raise SystemExit("FAIL: global cleartext is enabled")
if app.get(A+"networkSecurityConfig")!="@xml/network_security_config": raise SystemExit("FAIL: loopback-only network config missing")
print("PASS: minSdk 29; targetSdk 36; self-install permission removed; global cleartext disabled; exported activities have empty taskAffinity.")
for p in ("android.permission.QUERY_ALL_PACKAGES","android.permission.SYSTEM_ALERT_WINDOW"):
    print(("REVIEW: " if p in perms else "OK absent: ")+p)
