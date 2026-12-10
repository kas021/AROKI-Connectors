"""Align the reviewed AniWorld 0.3.3 artifact with the pinned public-media policy fixture.

Only adds the exact reviewed artifact hash to the existing AniWorld allowlist. The pinned
public-https policy and bounded-mirrors assertions are retained. Fails closed if the bytes
or the pinned fixture drift.
"""
import hashlib
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
candidate = (root / "connectors/aniworld-expansion.json").read_bytes()
manifest = json.loads(candidate)
reviewed_sha = "28d3270796999525e95a4065fcd16d81de27a062e659222bbfb0be8cb161a572"

if (hashlib.sha256(candidate).hexdigest() != reviewed_sha or manifest.get("id") != "aniworld-expansion"
        or manifest.get("version") != "0.3.3" or manifest.get("minimumAppVersion") != "2.0.36"):
    raise SystemExit("AniWorld candidate differs from the reviewed 0.3.3 release")
mirrors = manifest.get("operations", {}).get("streams", {}).get("mirrors") or []
if not mirrors or any(m.get("finalMediaPolicy") != "public-https" or m.get("variants") != ["sub"] for m in mirrors):
    raise SystemExit("Reviewed AniWorld release must keep Sub-only public-https mirrors")
if "bounded-mirrors-v1" not in (manifest.get("requiredEngineFeatures") or []):
    raise SystemExit("Reviewed AniWorld release must retain bounded mirrors")

path = root / "VireoCore/Tests/VireoCoreTests/DynamicMediaPolicyTests.swift"
source = path.read_text()
old = '''            "aniworld-expansion": [
                "29452d11051e21263d4cf344b8020099aecb000976120ce730f31326fe5c0e66"
            ]'''
new = '''            "aniworld-expansion": [
                "29452d11051e21263d4cf344b8020099aecb000976120ce730f31326fe5c0e66",
                "''' + reviewed_sha + '''"
            ]'''
if source.count(old) != 1:
    raise SystemExit("Pinned AniWorld policy fixture changed; manual review required")
path.write_text(source.replace(old, new))
print("Added reviewed AniWorld 0.3.3 artifact hash; policy and feature assertions retained")
