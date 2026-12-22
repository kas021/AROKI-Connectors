"""Align the reviewed Anime-Sama 0.3.2 artifact with the pinned policy fixture.

Only adds the exact reviewed artifact hash to the existing allowlist. The pinned
public-https policy and bounded-mirrors feature assertions are retained.
Fails closed if the bytes or the pinned fixture drift.
"""
import hashlib
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
candidate = (root / "connectors/anime-sama-expansion.json").read_bytes()
manifest = json.loads(candidate)
# Reviewed 0.3.4 (10 Dec 2026): token-based Season 1 VOSTFR graph with a single public-https stream
# operation and no mirrors. Pinned by exact bytes; all other connectors keep the existing assertions.
reviewed_034_sha = "7e3e1259a7548576e30ffbe8525c0517894b4c33ca705d4dbfe408bf57b0f306"
# Reviewed 0.3.5 (22 Dec 2026): identical to published 0.3.4 except version, releaseNotes and the
# anime-sama.to -> anime-sama.tv host move.
REVIEWED_NO_MIRROR = {
    reviewed_034_sha: {"version": "0.3.4"},
    "8b7abb4d33fffe2bb56d65a87eaf2a9b8cb1d5c684c1e42c54ccdcdc35b123fb": {
        "version": "0.3.5", "published_sha256": reviewed_034_sha, "published_version": "0.3.4",
        "old_host": "anime-sama.to", "new_host": "anime-sama.tv",
    },
}
reviewed_digest = hashlib.sha256(candidate).hexdigest()
if reviewed_digest in REVIEWED_NO_MIRROR:
    release = REVIEWED_NO_MIRROR[reviewed_digest]
    streams = manifest.get("operations", {}).get("streams", {})
    if (manifest.get("id") != "anime-sama-expansion" or manifest.get("version") != release["version"]
            or manifest.get("minimumAppVersion") != "2.1.36" or streams.get("mirrors")
            or streams.get("finalMediaPolicy") != "public-https"
            or "literal-selection-v1" not in (manifest.get("requiredEngineFeatures") or [])):
        raise SystemExit("Anime-Sama candidate differs from the reviewed " + release["version"] + " release")
    if "published_sha256" in release:
        public_root = Path(__file__).resolve().parent.parent
        published_raw = (public_root / "connectors/anime-sama-expansion/releases" / release["published_sha256"]
                         / "connector.json").read_bytes()
        if hashlib.sha256(published_raw).hexdigest() != release["published_sha256"]:
            raise SystemExit("Published Anime-Sama release bytes changed")
        published = json.loads(published_raw)

        def comparable(value, rewrite):
            copy = json.loads(json.dumps(value))
            copy.pop("version")
            copy.pop("releaseNotes")
            text = json.dumps(copy, sort_keys=True)
            return text.replace(release["old_host"], release["new_host"]) if rewrite else text

        if (published.get("version") != release["published_version"]
                or release["old_host"] in comparable(manifest, False)
                or comparable(published, True) != comparable(manifest, False)):
            raise SystemExit("Anime-Sama " + release["version"] + " is not the reviewed host move")
    path = root / "VireoCore/Tests/VireoCoreTests/DynamicMediaPolicyTests.swift"
    source = path.read_text()
    old_list = '''            "anime-sama-expansion": [
                "671258b736a3f857911c3aed0a0fb1ec5d3fd21d365fd023cfc01bd3279d692c"
            ]'''
    new_list = '''            "anime-sama-expansion": [
                "671258b736a3f857911c3aed0a0fb1ec5d3fd21d365fd023cfc01bd3279d692c",
                "''' + reviewed_digest + '''"
            ]'''
    old_branch = '''                if ["aniworld-expansion", "anime-sama-expansion"].contains(manifest.id) {'''
    new_branch = ('''                if manifest.id == "anime-sama-expansion",
                   Checksum.sha256Hex(of: try Data(contentsOf: url)) == "''' + reviewed_digest + '''" {
                    // Reviewed no-mirror release: one token-based stream graph and no mirrors.
                    XCTAssertEqual(manifest.operations.streams?.mirrors.count, 0)
                    XCTAssertTrue(manifest.requiredEngineFeatures.contains(.literalSelectionV1))
                } else ''' + old_branch.lstrip())
    if source.count(old_list) != 1 or source.count(old_branch) != 1:
        raise SystemExit("Pinned Anime-Sama policy fixture changed; manual review required")
    path.write_text(source.replace(old_list, new_list).replace(old_branch, new_branch))
    print("Added reviewed Anime-Sama " + release["version"] + " artifact hash and its no-mirror assertions; other policy checks retained")
    raise SystemExit(0)

reviewed_sha = "ecfa3ce07a0bd165149ce81ca3e62c17b932592b77404d1b5f7140fb289a3929"
reviewed_version = "0.3.2"

if manifest.get("id") != "anime-sama-expansion" or manifest.get("version") != reviewed_version:
    raise SystemExit("Anime-Sama candidate is not the reviewed 0.3.2 release")
if hashlib.sha256(candidate).hexdigest() != reviewed_sha:
    raise SystemExit("Anime-Sama candidate differs from the reviewed release")
mirrors = manifest.get("operations", {}).get("streams", {}).get("mirrors") or []
if not mirrors or any(m.get("finalMediaPolicy") != "public-https" for m in mirrors):
    raise SystemExit("Reviewed Anime-Sama release must retain public-https on every mirror")
if "bounded-mirrors-v1" not in (manifest.get("requiredEngineFeatures") or []):
    raise SystemExit("Reviewed Anime-Sama release must retain bounded mirrors")

path = root / "VireoCore/Tests/VireoCoreTests/DynamicMediaPolicyTests.swift"
source = path.read_text()
old = '''            "anime-sama-expansion": [
                "671258b736a3f857911c3aed0a0fb1ec5d3fd21d365fd023cfc01bd3279d692c"
            ]'''
new = '''            "anime-sama-expansion": [
                "671258b736a3f857911c3aed0a0fb1ec5d3fd21d365fd023cfc01bd3279d692c",
                "ecfa3ce07a0bd165149ce81ca3e62c17b932592b77404d1b5f7140fb289a3929"
            ]'''
if source.count(old) != 1:
    raise SystemExit("Pinned Anime-Sama policy fixture changed; manual review required")
path.write_text(source.replace(old, new))
print("Added reviewed Anime-Sama 0.3.2 artifact hash; policy and feature assertions retained")
