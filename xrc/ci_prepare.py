#!/usr/bin/env python3
"""CI-only build preparation for XRC GRAM debug APK (arm64-v8a).

- Narrows ABI filters to arm64-v8a (HONOR X7d) to cut native build time/size.
- Drops full native debug symbols for the test build.
- Writes a dummy google-services.json matching com.xrc.gram(.beta/.web) so the
  google-services Gradle plugin accepts the renamed package. Push notifications
  will NOT work with this dummy file; a real Firebase project owned by the
  account owner is required later. No official Firebase/API credentials are used.
"""
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "upstream"

app_gradle = SRC / "TMessagesProj_App" / "build.gradle"
s = app_gradle.read_text()
abi = os.environ.get("XRC_ABI", "arm64-v8a").strip()
assert abi in ("arm64-v8a", "x86_64"), f"unexpected XRC_ABI: {abi}"
s, n = re.subn(r'abiFilters "armeabi-v7a", "arm64-v8a", "x86", "x86_64"',
               f'abiFilters "{abi}"', s)
print(f"abiFilters narrowed to {abi}: {n}")
assert n >= 1, "abiFilters anchor not found"
s, n = re.subn(r"ndk\.debugSymbolLevel = 'FULL'", "ndk.debugSymbolLevel = 'NONE'", s)
print(f"debugSymbolLevel NONE: {n}")
app_gradle.write_text(s)


def dummy_google_services():
    clients = []
    for i, pkg in enumerate(("com.xrc.gram", "com.xrc.gram.beta", "com.xrc.gram.web")):
        clients.append({
            "client_info": {
                "mobilesdk_app_id": f"1:000000000000:android:000000000000000000000{i}",
                "android_client_info": {"package_name": pkg},
            },
            "oauth_client": [],
            "api_key": [{"current_key": "dummy-xrc-gram-no-firebase"}],
            "services": {
                "appinvite_service": {"other_platform_oauth_client": []},
            },
        })
    return {
        "project_info": {
            "project_number": "000000000000",
            "project_id": "xrc-gram-dummy",
            "storage_bucket": "xrc-gram-dummy.appspot.com",
        },
        "client": clients,
        "configuration_version": "1",
    }


payload = json.dumps(dummy_google_services(), indent=2) + "\n"
for module in ("TMessagesProj", "TMessagesProj_App"):
    target = SRC / module / "google-services.json"
    target.write_text(payload)
    print(f"dummy google-services.json -> {module}")
print("::warning title=XRC GRAM push disabled::Dummy google-services.json in use; "
      "FCM push notifications need the owner's real Firebase project for com.xrc.gram.")

# Wrap gradlew so compile errors surface as GitHub annotations (logs need auth).
gradlew = SRC / "gradlew"
real = SRC / "gradlew.real"
if gradlew.exists() and not real.exists():
    gradlew.rename(real)
    gradlew.write_text("""#!/bin/sh
# XRC GRAM CI wrapper: echo compiler errors as annotations on failure.
LOG="$(pwd)/xrc-gradle.log"
./gradlew.real "$@" > "$LOG" 2>&1
CODE=$?
tail -n 300 "$LOG"
if [ $CODE -ne 0 ]; then
  grep -E "error:|FAILED|What went wrong" -A2 "$LOG" | head -n 120 | while IFS= read -r line; do
    echo "::error title=XRC GRAM build::$line"
  done
fi
exit $CODE
""")
    gradlew.chmod(0o755)
    print("gradlew wrapped for error annotations")
