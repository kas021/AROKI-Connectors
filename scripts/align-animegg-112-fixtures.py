"""Install the exact reviewed AnimeGG 1.1.2 fixture contract; never change the engine or policy.

AnimeGG 1.1.2 (owner-approved 27 Dec 2026) must equal published 1.1.1 except for version,
releaseNotes and the reviewed keys below: the Popular list page and its card selector, the labelled
episode filter, slug-safe episode numbers, the Dub-show Sub guard and the 30 s timeout. The pinned
AnimeGG test asserts the 1.1.1 Popular route, so it is replaced with the reviewed 1.1.2 contract,
which keeps every other assertion and adds the new behaviour. Fails closed if bytes or the pin drift.
"""
import hashlib
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
reviewed_sha = "aea6bd8c013aff22e31646621fde71705f02afc3422772a0054c449fe2beb489"
published_sha = "fba5860444a3e3bf42f9712e515634a228a0975d1df9433421bcff9a578a6dee"
candidate = (root / "connectors/animegg.json").read_bytes()
if hashlib.sha256(candidate).hexdigest() != reviewed_sha:
    raise SystemExit("AnimeGG candidate differs from the reviewed 1.1.2 release")
manifest = json.loads(candidate)
public_root = Path(__file__).resolve().parent.parent
# AnimeGG 1.1.1 is published at its legacy path, the one the signed index names.
published_raw = (public_root / "connectors/animegg/connector.json").read_bytes()
if hashlib.sha256(published_raw).hexdigest() != published_sha:
    raise SystemExit("Published AnimeGG release bytes changed")
published = json.loads(published_raw)
if (manifest.get("id") != "animegg" or manifest.get("familyID") != "animegg" or manifest.get("version") != "1.1.2"
        or manifest.get("status") != "active" or published.get("version") != "1.1.1"
        or manifest.get("minimumAppVersion") != published.get("minimumAppVersion")
        or "requiredEngineFeatures" in manifest or manifest.get("allowedHosts") != published.get("allowedHosts")):
    raise SystemExit("AnimeGG candidate identity differs from the reviewed 1.1.2 release")

REVIEWED_VALUES = {
    ("limits", "timeoutMilliseconds"): 30000,
    ("operations", "discovery", "sections", 1, "request", "urlTemplate"): "https://www.animegg.org/popular-series",
    ("operations", "discovery", "sections", 1, "items", "collection"): "ul.popanime.cats li.fea",
    ("operations", "episodes", "extract", "collection"):
        'ul.newmanga > li > div:has(span.btn-dubbed), ul.newmanga > li > div:has(a:not([href*="-dub-episode-"]) > span.btn-subbed)',
    ("operations", "episodes", "extract", "fields", "availableVariants", "collection"):
        'span.btn-dubbed, a:not([href*="-dub-episode-"]) > span.btn-subbed',
    ("operations", "episodes", "extract", "fields", "episodeNumber", "transforms"):
        [{"op": "replaceFirst", "find": "-episode-", "with": "/"}, {"op": "lastPathComponent"}, {"op": "firstInteger"}],
    ("operations", "streams", "steps", 0, "extract", "context", "embedID", "selector"):
        'body:not(:has(div.titleep a[href$="-dub"])) ul#videos a[data-version^="{variant}"], '
        'ul#videos a[data-version="dubbed"][data-version^="{variant}"]',
}


def place(document, path, value):
    target = document
    for key in path[:-1]:
        target = target[key]
    if path[-1] not in target:
        raise SystemExit("Reviewed AnimeGG key is missing from the published release")
    target[path[-1]] = value


expected = json.loads(json.dumps(published))
for path, value in REVIEWED_VALUES.items():
    place(expected, path, value)
for key in ("version", "releaseNotes"):
    expected[key] = manifest[key]
if json.dumps(expected, sort_keys=True) != json.dumps(manifest, sort_keys=True):
    raise SystemExit("AnimeGG 1.1.2 changes more than the reviewed keys")

target = root / "VireoCore/Tests/VireoCoreTests/AnimeGGConnectorTests.swift"
if not target.is_file():
    raise SystemExit("Pinned AnimeGG fixture is missing; review required")
target.write_bytes((Path(__file__).parent / "fixtures/AnimeGGConnectorTests-1.1.2.swift").read_bytes())
print("Aligned exact reviewed AnimeGG 1.1.2 fixture contract; engine unchanged")
