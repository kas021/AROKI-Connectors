"""Admit only the exact reviewed 27 Dec 2026 stream-route updates and pin each with a native test.

The owner approved publishing these updates on 27 Dec 2026. Each candidate is pinned by exact bytes and
must equal its published predecessor as JSON outside version, releaseNotes and operations.streams. The
new stream routes are checked against a fixed per-module contract; request templates, headers and the
steps that fetch video are compared with the published ones.

AnimeUnity (ITA) 0.2.1: two mirrors read download rows [0] and [1]; each accepts only a Japanese row
for Sub and an Italian row for Dub, checked on the download list and again on the episode page.

Run by align-kept-20261126-fixtures.py. A candidate that is not listed here is left to that script.
"""
import hashlib
import json
from pathlib import Path

AUDIO_GUARD = ["sub:jpn", "dub:ita"]
VARIANT_TEMPLATE = [{"op": "template", "value": "{variant}:{value}"}]

REVIEWED = {
    "animeunity-it": {
        "sha256": "b6882913c5e7cada4ecb8230a1368691a095406df7d6fc51707650e70d2628bd",
        "version": "0.2.1",
        "published_sha256": "14dd19ae3732fe00ed3ba9384c0c0e085289fda7e8c648eadf9d20b3bd5cfb49",
        "published_version": "0.2.0",
        "test_class": "AnimeUnityIT021StreamRouteTests",
    },
}


def _animeunity_streams_ok(streams, published_streams):
    published = published_streams["mirrors"]
    mirrors = streams.get("mirrors")
    if set(streams) != {"mirrors"} or not isinstance(mirrors, list) or len(mirrors) != 2:
        return False
    for row, mirror in enumerate(mirrors):
        if (set(mirror) != {"variants", "steps", "playbackHeaders"} or mirror["variants"] != ["sub", "dub"]
                or mirror["playbackHeaders"] != published[0]["playbackHeaders"] or len(mirror["steps"]) != 4):
            return False
        downloads, page = mirror["steps"][0], mirror["steps"][1]
        if downloads["request"] != published[0]["steps"][0]["request"] or page["request"] != published[0]["steps"][1]["request"]:
            return False
        if downloads["response"] != published[0]["steps"][0]["response"] or page["response"] != published[0]["steps"][1]["response"]:
            return False
        if downloads["extract"] != {"context": {
                "video": {"path": "[%d].id" % row},
                "audio": {"path": "[%d].language" % row, "transforms": VARIANT_TEMPLATE, "allowedValues": AUDIO_GUARD}}}:
            return False
        published_page = json.loads(json.dumps(published[0]["steps"][1]["extract"]))
        published_page["context"]["pageaudio"] = {"path": "props.video.language", "transforms": VARIANT_TEMPLATE,
                                                  "allowedValues": AUDIO_GUARD}
        if page["extract"] != published_page:
            return False
        if mirror["steps"][2:] != published[0]["steps"][2:]:
            return False
    return True


CONTRACTS = {"animeunity-it": _animeunity_streams_ok}
ASSERTIONS = {
    "animeunity-it": "XCTAssertEqual(manifest.operations.streams?.mirrors.map(\\.variants), [[.sub, .dub], [.sub, .dub]])",
}


def admit(root, connector_id):
    """Return False when the candidate is not a reviewed stream update; exit non-zero when it is malformed."""
    entry = REVIEWED.get(connector_id)
    candidate_raw = (root / "connectors" / (connector_id + ".json")).read_bytes()
    if entry is None or hashlib.sha256(candidate_raw).hexdigest() != entry["sha256"]:
        return False
    manifest = json.loads(candidate_raw)
    public_root = Path(__file__).resolve().parent.parent
    published_raw = (public_root / "connectors" / connector_id / "releases" / entry["published_sha256"]
                     / "connector.json").read_bytes()
    if hashlib.sha256(published_raw).hexdigest() != entry["published_sha256"]:
        raise SystemExit("Published " + connector_id + " release bytes changed")
    published = json.loads(published_raw)
    if published["version"] != entry["published_version"]:
        raise SystemExit("Published " + connector_id + " release is not the reviewed predecessor")
    if (manifest["id"] != connector_id or manifest["familyID"] != connector_id or manifest["status"] != "active"
            or manifest["version"] != entry["version"] or manifest["minimumAppVersion"] != published["minimumAppVersion"]):
        raise SystemExit(connector_id + " candidate identity differs from the reviewed stream update")

    def rest(value):
        copy = json.loads(json.dumps(value))
        for key in ("version", "releaseNotes"):
            copy.pop(key)
        copy["operations"].pop("streams")
        return json.dumps(copy, sort_keys=True)

    if rest(manifest) != rest(published):
        raise SystemExit(connector_id + " changes more than version, notes and the stream routes")
    if not CONTRACTS[connector_id](manifest["operations"]["streams"], published["operations"]["streams"]):
        raise SystemExit(connector_id + " stream routes are not the reviewed ones")

    test = root / "VireoCore/Tests/VireoCoreTests" / (entry["test_class"] + ".swift")
    if test.exists():
        raise SystemExit("Unexpected existing " + connector_id + " stream test")
    test.write_text('''import XCTest
@testable import VireoCore

final class %(cls)s: XCTestCase {
    func testReviewedStreamUpdateValidates() throws {
        let root = URL(fileURLWithPath: #file)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
        let data = try Data(contentsOf: root.appendingPathComponent("connectors/%(id)s.json"))
        XCTAssertEqual(Checksum.sha256Hex(of: data), "%(sha)s")
        let manifest = try ConnectorValidator.validate(manifestData: data)
        XCTAssertEqual(manifest.id, "%(id)s")
        XCTAssertEqual(manifest.familyID, "%(id)s")
        XCTAssertEqual(manifest.version.description, "%(version)s")
        XCTAssertEqual(manifest.minimumAppVersion.description, "%(minimum)s")
        XCTAssertEqual(manifest.status, .active)
        %(streams)s
    }
}
''' % {"cls": entry["test_class"], "id": connector_id, "sha": entry["sha256"], "version": entry["version"],
       "minimum": published["minimumAppVersion"], "streams": ASSERTIONS[connector_id]})
    print("Verified exact reviewed " + connector_id + " " + entry["version"] + "; identical to published "
          + entry["published_version"] + " except version, releaseNotes and the reviewed stream routes")
    return True
