"""Patch the generated android/app/build.gradle for a standalone release build. Run from mobile/android.

Embeds the JavaScript bundle. Signs with the owner's release key when HUNTX_KEYSTORE_FILE is set
(with HUNTX_KEYSTORE_PASSWORD, HUNTX_KEY_ALIAS, HUNTX_KEY_PASSWORD), otherwise with the debug key.
"""
import os
import re
from pathlib import Path

path = Path("app/build.gradle")
source = path.read_text()


def block(text, marker, start_at=0):
    start = text.find(marker, start_at)
    if start < 0:
        raise SystemExit(f"Gradle block not found: {marker}")
    brace = text.find("{", start)
    depth = 0
    for i in range(brace, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return start, brace, i
    raise SystemExit(f"Unmatched Gradle block: {marker}")


# 1. Never skip JS bundling for any variant.
start, _, end = block(source, "react {")
lines = [l for l in source[start:end].splitlines() if not l.strip().startswith("debuggableVariants")]
source = source[:start] + "\n".join(lines + ["    debuggableVariants = []"]) + "\n" + source[end:]

# 2. Optional release signing config. Passwords are read by Gradle from the environment, never written to disk.
release_key = bool(os.getenv("HUNTX_KEYSTORE_FILE"))
if release_key:
    _, brace, _ = block(source, "signingConfigs {")
    source = source[:brace + 1] + """
        huntxRelease {
            storeFile file(System.getenv("HUNTX_KEYSTORE_FILE"))
            storePassword System.getenv("HUNTX_KEYSTORE_PASSWORD")
            keyAlias System.getenv("HUNTX_KEY_ALIAS")
            keyPassword System.getenv("HUNTX_KEY_PASSWORD")
        }""" + source[brace + 1:]

# 3. Point the release build type at it.
config = "signingConfigs.huntxRelease" if release_key else "signingConfigs.debug"
types_start, _, _ = block(source, "buildTypes {")
rel_start, rel_brace, rel_end = block(source, "release {", types_start)
release = source[rel_start:rel_end]
if "signingConfig" in release:
    release = re.sub(r"(?m)^(\s*)signingConfig\s+.*$", rf"\1signingConfig {config}", release, count=1)
else:
    cut = rel_brace - rel_start + 1
    release = release[:cut] + f"\n            signingConfig {config}" + release[cut:]
source = source[:rel_start] + release + source[rel_end:]
path.write_text(source)
print("Release build configured: embedded JS bundle, signing with " + ("the owner release key." if release_key else "the debug key."))
