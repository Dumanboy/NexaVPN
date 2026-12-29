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
if "targetSdk 36" not in gradle: raise SystemExit("FAIL: targetSdk must be 36")
if "android.permission.REQUEST_INSTALL_PACKAGES" in perms: raise SystemExit("FAIL: REQUEST_INSTALL_PACKAGES remains")
if app.get(A+"usesCleartextTraffic","").lower()!="false": raise SystemExit("FAIL: global cleartext is enabled")
if app.get(A+"networkSecurityConfig")!="@xml/network_security_config": raise SystemExit("FAIL: loopback-only network config missing")
print("PASS: targetSdk 36; self-install permission removed; global cleartext disabled.")
for p in ("android.permission.QUERY_ALL_PACKAGES","android.permission.SYSTEM_ALERT_WINDOW"):
    print(("REVIEW: " if p in perms else "OK absent: ")+p)
