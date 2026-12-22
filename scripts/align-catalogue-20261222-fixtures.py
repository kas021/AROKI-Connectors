"""Admit only the exact reviewed 22 Dec 2026 Home/Browse catalogue additions and pin each with a native test.

The owner approved publishing these updates on 22 Dec 2026. Each candidate is pinned by exact bytes and
must equal its published predecessor as JSON except for: version, releaseNotes, the added "discovery"
capability and the new operations.discovery lists. Search, details, episodes, streams, allowed hosts,
limits, required engine features and authorization are unchanged. Every list reuses the search
operation's item mapping and request headers and reads the host search already reads.

KickAssAnime 0.2.0 additionally carries the reviewed kaa.lt -> kaa.al site move (the site now answers
on kaa.al only), so it is compared with published 0.1.2 after that one host rewrite. Its two lists
are the site's own Popular and Recently updated JSON lists; Popular rows carry no language field, so
that list reads the same rows without the search language filter.

Run by align-kept-20261126-fixtures.py. A candidate that is not listed here is left to that script.
"""
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

REVIEWED = {
    "animeworld-it": {
        "sha256": "6243175e3fb6bbf035278c6580e2880b6a55726f8826800677c3c84a2ca332e4",
        "version": "0.2.0",
        "published_sha256": "25c06687530e8181c62ae3e3cc8ddc523ae3b59f0180a10ea5698e02491e2871",
        "published_version": "0.1.1",
        "sections": ["popular", "recent", "ongoing", "top-rated", "azione", "commedia", "fantasy", "romantico"],
        "test_class": "AnimeWorldIT020CatalogueTests",
    },
    "animeunity-it": {
        "sha256": "14dd19ae3732fe00ed3ba9384c0c0e085289fda7e8c648eadf9d20b3bd5cfb49",
        "version": "0.2.0",
        "published_sha256": "f68ddde97b6e9f0f4c26d275e5c63b0402a43d1d957da25fa14d739d571e2ef2",
        "published_version": "0.1.2",
        "sections": ["popular", "recent", "ongoing", "top-rated", "action", "comedy", "fantasy", "romance"],
        "test_class": "AnimeUnityIT020CatalogueTests",
    },
    "kickassanime": {
        "sha256": "b60bfe636218d73ca8ebdde8ee7eb04b90f6db9fc51a6fdfcce232dd7a894f36",
        "version": "0.2.0",
        "published_sha256": "c5204dc83cf8f7a9cd4a56969400bf1475537b0415b562aa6ff2341958ed6ae3",
        "published_version": "0.1.2",
        "old_host": "kaa.lt",
        "new_host": "kaa.al",
        "sections": ["popular", "recent"],
        "max_pages": {"popular": 20, "recent": 10},
        "unfiltered": ["popular"],
        "test_class": "KickAssAnime020CatalogueTests",
    },
}


def admit(root, connector_id):
    """Return False when the candidate is not a reviewed catalogue addition; exit non-zero when it is malformed."""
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
    if published["version"] != entry["published_version"] or "discovery" in published["operations"]:
        raise SystemExit("Published " + connector_id + " release is not the reviewed predecessor")
    if (manifest["id"] != connector_id or manifest["familyID"] != connector_id or manifest["status"] != "active"
            or manifest["version"] != entry["version"] or manifest["minimumAppVersion"] != "2.1.36"):
        raise SystemExit(connector_id + " candidate identity differs from the reviewed catalogue addition")

    def rest(value, rewrite=False):
        copy = json.loads(json.dumps(value))
        for key in ("version", "releaseNotes", "capabilities"):
            copy.pop(key)
        copy["operations"].pop("discovery", None)
        text = json.dumps(copy, sort_keys=True)
        return text.replace(entry["old_host"], entry["new_host"]) if rewrite and "old_host" in entry else text

    if "old_host" in entry and entry["old_host"] in rest(manifest):
        raise SystemExit(connector_id + " still names the old host")
    if rest(manifest) != rest(published, rewrite=True):
        raise SystemExit(connector_id + " changes more than version, notes, the reviewed host move and the catalogue")
    if manifest["capabilities"] != ["discovery"] + published["capabilities"]:
        raise SystemExit(connector_id + " capabilities are not the published ones plus discovery")

    discovery = manifest["operations"]["discovery"]
    search = manifest["operations"]["search"]
    search_host = urlsplit(search["request"]["urlTemplate"]).hostname
    if set(discovery) != {"sections"} or [s["id"] for s in discovery["sections"]] != entry["sections"]:
        raise SystemExit(connector_id + " catalogue lists differ from the reviewed ones")
    for section in discovery["sections"]:
        request = section["request"]
        url = urlsplit(request["urlTemplate"])
        items = search["items"]
        if section["id"] in entry.get("unfiltered", []):
            # Same fields as search, read from the same rows without the search-only row filter.
            items = dict(items, collection=items["collection"]["path"])
        headers = search["request"]["headers"]
        if "old_host" in entry:
            # A GET list sends the search headers except Origin, which only the search POST needs.
            headers = {key: value for key, value in headers.items() if key != "Origin"}
        max_pages = entry.get("max_pages", {}).get(section["id"], 25)
        if (set(section) != {"id", "title", "semantic", "request", "response", "items", "pagination"}
                or set(request) != {"method", "urlTemplate", "headers"} or request["method"] != "GET"
                or url.scheme != "https" or url.hostname != search_host
                or request["headers"] != headers
                or section["response"] != search["response"] or section["items"] != items
                or section["pagination"] != {"type": "pageParam", "start": 1, "maxPages": max_pages}
                or request["urlTemplate"].count("{page}") != 1 or "{" in request["urlTemplate"].replace("{page}", "")):
            raise SystemExit(connector_id + " catalogue list " + section["id"] + " is not a reviewed search-shaped list")

    test = root / "VireoCore/Tests/VireoCoreTests" / (entry["test_class"] + ".swift")
    if test.exists():
        raise SystemExit("Unexpected existing " + connector_id + " catalogue test")
    test.write_text('''import XCTest
@testable import VireoCore

final class %(cls)s: XCTestCase {
    func testReviewedCatalogueAdditionValidates() throws {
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
        XCTAssertEqual(manifest.minimumAppVersion.description, "2.1.36")
        XCTAssertEqual(manifest.status, .active)
        XCTAssertTrue(manifest.capabilities.contains(.discovery))
        XCTAssertEqual(manifest.operations.discovery?.sections.map(\\.id), [%(sections)s])
%(items)s
    }
}
''' % {"cls": entry["test_class"], "id": connector_id, "sha": entry["sha256"], "version": entry["version"],
       "sections": ", ".join('"' + s + '"' for s in entry["sections"]),
       "items": ("        XCTAssertEqual(manifest.operations.discovery?.sections.map(\\.items),\n"
                 "                       Array(repeating: manifest.operations.search.items, count: %d))" % len(entry["sections"]))
                if "old_host" not in entry else
                ('        XCTAssertTrue(manifest.allowedHosts.contains { $0.matches(host: "%s") })\n'
                 '        XCTAssertFalse(manifest.allowedHosts.contains { $0.matches(host: "%s") })\n'
                 "        XCTAssertEqual(manifest.operations.streams?.variants, [.sub])"
                 % (entry["new_host"], entry["old_host"]))})
    print("Verified exact reviewed " + connector_id + " " + entry["version"] + "; identical to published "
          + entry["published_version"] + " except version, releaseNotes, "
          + ((entry["old_host"] + " -> " + entry["new_host"] + ", ") if "old_host" in entry else "") + "and the added "
          + str(len(entry["sections"])) + "-list catalogue")
    return True


if __name__ == "__main__":
    if not admit(Path(sys.argv[1]), sys.argv[2]):
        raise SystemExit("No reviewed 22 Dec 2026 catalogue addition for " + sys.argv[2])
