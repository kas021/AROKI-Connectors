"""Install the exact reviewed Synthetiq Anime fixture contract; never change the engine or policy.

0.1.4 only adds card genres/year/status. 0.1.5 (owner-approved 22 Dec 2026) equals published 0.1.4 except
version, releaseNotes and one added transform on the stream address and on the caption address, which
removes a doubled address prefix. The public-media policy list is extended with the exact reviewed
digest (no check removed), the reviewed graph fixtures are re-versioned, and card-metadata regressions
are added. Each digest is fixed, so a changed candidate cannot rewrite its own contract.
"""
import hashlib
import json
import sys
from pathlib import Path

REVIEWED = {
    "a8f250f5fde24744d451ca8d93e1bcf920b8756935e48212e61bf545db50c6eb": {
        "version": "0.1.4", "graph_fixture": "SynthetiqAnimeCandidateGraphTests-0.1.4.swift",
    },
    "b193fab6528bd10f759fbe2169af99c3fc534480944330666eeb3a84f645c094": {
        "version": "0.1.5", "graph_fixture": "SynthetiqAnimeCandidateGraphTests-0.1.5.swift",
        "published_sha256": "a8f250f5fde24744d451ca8d93e1bcf920b8756935e48212e61bf545db50c6eb",
        "published_version": "0.1.4",
    },
    # 0.1.6 (owner-approved 27 Dec 2026): streams become two mirrors. Mirror A is the published 0.1.5
    # stream graph byte for byte; mirror B is A with only AniKage's ken server and its m3u8 relay route.
    "9a77e3ec68e2e3a5e9dd4a2a95a3a369abefb90c83f64be0c570716a306c1397": {
        "version": "0.1.6", "graph_fixture": "SynthetiqAnimeCandidateGraphTests-0.1.6.swift",
        "published_sha256": "b193fab6528bd10f759fbe2169af99c3fc534480944330666eeb3a84f645c094",
        "published_version": "0.1.5", "kind": "ken-mirror",
    },
}
KOTO_SOURCES = "sources?provider=koto&lang={variant}&refresh=1"
KEN_SOURCES = "sources?provider=ken&lang={variant}"
RELAY = "https://og.bakayaro.live/"
KEN_RELAY = "https://og.bakayaro.live/m3u8/"


def ken_mirror(koto):
    """The reviewed ken mirror: the koto graph with only the server and the video relay route changed."""
    ken = json.loads(json.dumps(koto))
    step = ken["steps"][2]
    template = step["request"]["urlTemplate"]
    if template.count(KOTO_SOURCES) != 1 or not template.endswith(KOTO_SOURCES):
        raise SystemExit("Published Synthetiq Anime source route changed")
    step["request"]["urlTemplate"] = template.replace(KOTO_SOURCES, KEN_SOURCES)
    transforms = step["extract"]["fields"]["url"]["transforms"]
    if transforms != [{"op": "template", "value": RELAY + "{value}", "encodeValue": False}, UNDOUBLE]:
        raise SystemExit("Published Synthetiq Anime video address transforms changed")
    step["extract"]["fields"]["url"]["transforms"] = [
        {"op": "template", "value": KEN_RELAY + "{value}", "encodeValue": False},
        {"op": "replaceFirst", "find": KEN_RELAY + "https://", "with": "https://"}]
    return ken
UNDOUBLE = {"op": "replaceFirst", "find": "https://og.bakayaro.live/https://", "with": "https://"}

root = Path(sys.argv[1])
candidate = (root / "connectors/synthetiq-anime-testing.json").read_bytes()
manifest = json.loads(candidate)
digest = hashlib.sha256(candidate).hexdigest()
release = REVIEWED.get(digest)
if (release is None or manifest.get("id") != "synthetiq-anime-testing"
        or manifest.get("version") != release["version"] or manifest.get("minimumAppVersion") != "2.1.36"
        or "typed-graph-context-v1" not in manifest.get("requiredEngineFeatures", [])):
    raise SystemExit("Manifest differs from the reviewed Synthetiq Anime releases")
if "published_sha256" in release:
    public_root = Path(__file__).resolve().parent.parent
    published_raw = (public_root / "connectors/synthetiq-anime-testing/releases" / release["published_sha256"]
                     / "connector.json").read_bytes()
    if hashlib.sha256(published_raw).hexdigest() != release["published_sha256"]:
        raise SystemExit("Published Synthetiq Anime release bytes changed")
    published = json.loads(published_raw)
    if published.get("version") != release["published_version"]:
        raise SystemExit("Published Synthetiq Anime release is not the reviewed predecessor")

    def without_fix(value, fixed):
        copy = json.loads(json.dumps(value))
        copy.pop("version")
        copy.pop("releaseNotes")
        extract = copy["operations"]["streams"]["steps"][2]["extract"]
        for transforms in (extract["fields"]["url"]["transforms"], extract["subtitles"]["fields"]["url"]["transforms"]):
            if fixed:
                if len(transforms) != 2 or transforms[1] != UNDOUBLE:
                    raise SystemExit("Synthetiq Anime " + release["version"] + " is not the reviewed address fix")
                transforms.pop()
            elif len(transforms) != 1:
                raise SystemExit("Published Synthetiq Anime address transforms changed")
        return copy

    if release.get("kind") == "ken-mirror":
        koto = published["operations"]["streams"]
        if manifest["operations"]["streams"] != {"mirrors": [koto, ken_mirror(koto)]}:
            raise SystemExit("Synthetiq Anime 0.1.6 stream mirrors are not the reviewed koto + ken pair")
        if manifest["requiredEngineFeatures"] != published["requiredEngineFeatures"] + ["bounded-mirrors-v1"]:
            raise SystemExit("Synthetiq Anime 0.1.6 features are not the published ones plus bounded mirrors")

        def rest(value):
            copy = json.loads(json.dumps(value))
            for key in ("version", "releaseNotes", "requiredEngineFeatures"):
                copy.pop(key)
            copy["operations"].pop("streams")
            return copy

        if rest(manifest) != rest(published):
            raise SystemExit("Synthetiq Anime 0.1.6 changes more than the reviewed stream mirrors")
    elif without_fix(manifest, True) != without_fix(published, False):
        raise SystemExit("Synthetiq Anime " + release["version"] + " changes more than the reviewed address fix")
tests = root / "VireoCore/Tests/VireoCoreTests"
fixtures = Path(__file__).parent / "fixtures"
path = tests / "DynamicMediaPolicyTests.swift"
source = path.read_text()
anchor = '"ad1fc55f034fdaccff68fd64021165736ff760b14fc1f8e4aa64b9418f5077d1"'
if source.count(anchor) != 1 or digest in source:
    raise SystemExit("Pinned public-media policy fixture drifted; review required")
# Append this exact reviewed artifact only. Do not remove any policy checks.
path.write_text(source.replace(anchor, anchor + ',\n                "' + digest + '"'))
for name, target in ((release["graph_fixture"], "SynthetiqAnimeCandidateGraphTests.swift"),
                     ("NicheCardMetadataTests-synthetiq-anime-0.1.4.swift", "SynthetiqAnimeNicheCardTests.swift")):
    if (tests / target).exists():
        raise SystemExit("Unexpected existing release fixture; review required")
    (tests / target).write_bytes((fixtures / name).read_bytes())
print("Aligned exact reviewed Synthetiq Anime " + release["version"] + " fixture contract; engine unchanged")
