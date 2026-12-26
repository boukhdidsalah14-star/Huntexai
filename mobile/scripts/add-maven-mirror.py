"""Add a Maven Central mirror to the generated Android project (run from mobile/android).

Maven Central sometimes answers 429 to CI runners, so the mirror goes in front of it.
"""
from pathlib import Path
import re

MIRROR = 'maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2") }'


def patch_settings(source):
    if MIRROR in source:
        return source
    # Expo's template has no pluginManagement repositories. Declaring any replaces
    # Gradle's default (the plugin portal), so the full list is spelled out.
    block = ("pluginManagement {\n    repositories {\n        " + MIRROR +
             "\n        gradlePluginPortal()\n        google()\n        mavenCentral()\n    }\n")
    patched, count = re.subn(r"pluginManagement\s*\{[ \t]*\n", lambda _: block, source, count=1)
    if not count:
        raise SystemExit("settings.gradle: missing pluginManagement block")
    return patched


def patch_build(source):
    if MIRROR in source:
        return source
    patched, count = re.subn(r"^([ \t]*)mavenCentral\(\)", lambda m: m[1] + MIRROR + "\n" + m[0], source, flags=re.M)
    if not count:
        raise SystemExit("build.gradle: missing mavenCentral()")
    return patched


if __name__ == "__main__":
    for name, patch in (("settings.gradle", patch_settings), ("build.gradle", patch_build)):
        path = Path(name)
        path.write_text(patch(path.read_text()))
        print("Maven mirror configured in " + name)
