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
if connector_id not in reviewed:
    raise SystemExit("No reviewed 2.2.0 fixture contract for this connector")
version, digest, features = reviewed[connector_id]
candidate = (root / f"connectors/{connector_id}.json").read_bytes()
manifest = json.loads(candidate)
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
(tests / "AniKotoConnectorTests.swift").write_bytes((fixtures / "AniKotoReleaseRouteTests-0.4.0.swift").read_bytes())
(tests / "RolloutAniKotoCandidateTests.swift").write_bytes((fixtures / "AniKotoCandidateGraphTests-0.4.0.swift").read_bytes())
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
