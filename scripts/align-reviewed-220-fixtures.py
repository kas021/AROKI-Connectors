"""Install exact reviewed fixtures for a module that requires Aroki 2.2.0.

Runs only against the 2.2.0 validator pin. The candidate digest is fixed, so a
changed candidate cannot rewrite its own test contract. Never edits engine code.
"""
import hashlib
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
connector_id = sys.argv[2]
reviewed = {
    "anikoto": ("0.4.0", "8e8086d43d1a2e147f307da2deae6c758465344b0b3a6385a131f1f8081007e7",
                ("typed-graph-context-v1", "alternate-origins-v1", "selection-alternatives-v1")),
    # One Pace 2.2.2: the site retired the Pixeldrain lists 2.2.1 aggregated, so the
    # module now reads the watch-page cards and each episode's own 720p link.
    "onepace": ("2.2.2", "2bd4c494f91d9ebba4fe28e6a73334c134c761a1fb866e1e97530c82db07b8e9",
                ("literal-selection-v1", "line-literal-assignment-v1")),
}
# AniKoto 0.4.1 (owner-approved 27 Dec 2026, same 2.2.0 minimum): equals published 0.4.0 except
# version, releaseNotes and one stream mirror added between the two published ones.
ANIKOTO_041 = ("0.4.1", "4dff5375813aeb649fbbc1da631c14a98c7dbf6b9ed88e38f7c693d8e7367128",
               ("typed-graph-context-v1", "alternate-origins-v1", "selection-alternatives-v1"))
ANIKOTO_040_PUBLISHED = "8e8086d43d1a2e147f307da2deae6c758465344b0b3a6385a131f1f8081007e7"
if connector_id not in reviewed:
    raise SystemExit("No reviewed 2.2.0 fixture contract for this connector")
candidate = (root / f"connectors/{connector_id}.json").read_bytes()
manifest = json.loads(candidate)
if connector_id == "anikoto" and hashlib.sha256(candidate).hexdigest() == ANIKOTO_041[1]:
    version, digest, features = ANIKOTO_041
    published_raw = (Path(__file__).resolve().parent.parent / "connectors/anikoto/releases"
                     / ANIKOTO_040_PUBLISHED / "connector.json").read_bytes()
    if hashlib.sha256(published_raw).hexdigest() != ANIKOTO_040_PUBLISHED:
        raise SystemExit("Published AniKoto 0.4.0 release bytes changed")
    published = json.loads(published_raw)
    old_mirrors = published["operations"]["streams"]["mirrors"]
    new_mirrors = manifest["operations"]["streams"].get("mirrors", [])
    added = new_mirrors[1] if len(new_mirrors) == 3 else {}
    last = (added.get("steps") or [{}])[-1]
    if (published.get("version") != "0.4.0" or len(old_mirrors) != 2 or len(new_mirrors) != 3
            or new_mirrors[0] != old_mirrors[0] or new_mirrors[2] != old_mirrors[1]
            or added.get("variants") != ["sub", "dub"] or added.get("finalMediaPolicy") != "public-https"
            or added.get("playbackHeaders") != old_mirrors[0].get("playbackHeaders")
            or len(added.get("steps", [])) != 4 or added["steps"][1] != old_mirrors[0]["steps"][1]
            or "sources?provider=ken&lang={variant}" not in last.get("request", {}).get("urlTemplate", "")):
        raise SystemExit("AniKoto 0.4.1 stream mirrors are not the reviewed koto, ken, koto set")

    def rest(value):
        copy = json.loads(json.dumps(value))
        for key in ("version", "releaseNotes"):
            copy.pop(key)
        copy["operations"]["streams"].pop("mirrors")
        return json.dumps(copy, sort_keys=True)

    if rest(manifest) != rest(published):
        raise SystemExit("AniKoto 0.4.1 changes more than version, notes and the added mirror")
else:
    version, digest, features = reviewed[connector_id]
if (hashlib.sha256(candidate).hexdigest() != digest or manifest.get("id") != connector_id
        or manifest.get("version") != version or manifest.get("minimumAppVersion") != "2.2.0"
        or manifest.get("status") != "active"
        or any(f not in manifest.get("requiredEngineFeatures", []) for f in features)):
    raise SystemExit("Manifest differs from the reviewed 2.2.0 release")
tests = root / "VireoCore/Tests/VireoCoreTests"
fixtures = Path(__file__).parent / "fixtures"
if connector_id == "onepace":
    # The pinned test asserts the retired 2.2.1 aggregation. Replace it with the
    # reviewed 2.2.2 contract; no other pinned test reads this manifest.
    if (set(manifest.get("allowedHosts", [])) != {"onepace.net", "www.onepace.net", "pixeldrain.net", "pixeldrain.com"}
            or manifest.get("familyID") != "onepace" or manifest.get("releaseTrack") != "stable"
            or "episodeAggregation" in manifest.get("operations", {})
            or set(manifest.get("requiredEngineFeatures", [])) != set(features)):
        raise SystemExit("One Pace candidate differs from the reviewed 2.2.2 contract")
    target = tests / "OnePaceConnectorTests.swift"
    if not target.is_file():
        raise SystemExit("Pinned One Pace fixture is missing; review required")
    target.write_bytes((fixtures / "OnePaceConnectorTests-2.2.2.swift").read_bytes())
    print(f"Aligned exact reviewed {connector_id} {version} fixture contract for the 2.2.0 pin; engine unchanged")
    raise SystemExit(0)
(tests / "AniKotoConnectorTests.swift").write_bytes((fixtures / f"AniKotoReleaseRouteTests-{version}.swift").read_bytes())
(tests / "RolloutAniKotoCandidateTests.swift").write_bytes((fixtures / f"AniKotoCandidateGraphTests-{version}.swift").read_bytes())
# The pinned suite asserts no published manifest uses the 2.2.0 features yet.
# Exempt this exact reviewed artifact only; every other manifest stays checked.
path = tests / "AlternateOriginsTests.swift"
source = path.read_text()
anchor = ("        for file in files {\n"
          "            let manifest = try ConnectorValidator.validate(manifestData: Data(contentsOf: file))\n"
          "            XCTAssertEqual(manifest.alternateOrigins, [], file.lastPathComponent)\n")
if source.count(anchor) != 1:
    raise SystemExit("Pinned alternate-origins fixture drifted; review required")
exempt = ("        for file in files {\n"
          f'            if file.lastPathComponent == "{connector_id}.json",\n'
          f'               Checksum.sha256Hex(of: try Data(contentsOf: file)) == "{digest}" {{ continue }}\n')
path.write_text(source.replace(anchor, exempt + anchor[len("        for file in files {\n"):]))
print(f"Aligned exact reviewed {connector_id} {version} fixture contract for the 2.2.0 pin; engine unchanged")
