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

# Reviewed 0.3.4 (owner-approved 28 Dec 2026): adds German Dub. It must equal published 0.3.3 except
# version, releaseNotes, language mul -> de, the season collection and panel variant below (a second
# Dub panel per season tab on shows whose header lists German Dub, at most 7 tabs), and the mirrors:
# German Sub and English Sub keyed on language id + track key, plus a Dub-only German Dub mirror.
REVIEWED_034_SHA = "bb345ce61329dcad0ad6849b5d17ec066721bebd010d469a34eb9c34a0e12a66"
SEASON_TABS = "#season-nav a[data-season-pill][href*='/staffel-']:not([href*='/episode-'])"
COLLECTION_034 = (SEASON_TABS + ", body:has(.series-hero__langs a[href='/genre/ger']) #season-nav "
                  "ul:not(:has(li:nth-child(9))) li:has(a[data-season-pill][href*='/staffel-']:not([href*='/episode-']))")
VARIANT_034 = {"selector": "li", "part": "text", "fallbacks": [{"literal": "sub"}], "transforms": [
    {"op": "replaceFirst", "find": "sub", "with": "]sub["}, {"op": "template", "value": "dub[{value}]"},
    {"op": "removeBracketedSegments"}, {"op": "replaceFirst", "find": "dubsub", "with": "sub"}]}
BUTTONS_034 = [
    (["sub"], "button[data-language-id='3'][data-track-key='ja+de'][data-provider-name='Vidmoly'][data-play-url]", 0),
    (["sub"], "button[data-language-id='2'][data-track-key='ja+en'][data-provider-name='Vidmoly'][data-play-url]", 1),
    (["dub"], "button[data-language-id='1'][data-track-key='de'][data-provider-name='Vidmoly'][data-play-url]", 0),
]
# Reviewed 0.3.5: hides episodes AniWorld lists without any video player (not released yet) and leaves
# the "new on AniWorld" row out of Home. It must equal published 0.3.4 except version, releaseNotes
# and the two selectors below.
REVIEWED_035_SHA = "b7805e526bcb14cfa3ce8f3f3219b88db8b66638e851d6b10692c547a49ac13b"
ROWS_034 = "tr.episode-row[onclick*='/episode-']"
ROWS_035 = ROWS_034 + ":has(.episode-watch-cell img)"
POSTERS_034 = "a.v2-poster[href^='/anime/']:not([href*='/staffel-']):has(.v2-poster__title[title])"
POSTERS_035 = "section:not([aria-labelledby='v2-new-title']) " + POSTERS_034
if hashlib.sha256(candidate).hexdigest() == REVIEWED_035_SHA:
    published_raw = (Path(__file__).resolve().parent.parent / "connectors/aniworld-expansion/releases"
                     / REVIEWED_034_SHA / "connector.json").read_bytes()
    if hashlib.sha256(published_raw).hexdigest() != REVIEWED_034_SHA:
        raise SystemExit("Published AniWorld 0.3.4 release bytes changed")
    expected = json.loads(published_raw)
    if (expected.get("version") != "0.3.4" or manifest.get("version") != "0.3.5"
            or expected["operations"]["episodes"]["panels"]["items"]["collection"] != ROWS_034
            or expected["operations"]["discovery"]["sections"][0]["items"]["collection"] != POSTERS_034):
        raise SystemExit("AniWorld candidate differs from the reviewed 0.3.5 release")
    for key in ("version", "releaseNotes"):
        expected[key] = manifest[key]
    expected["operations"]["episodes"]["panels"]["items"]["collection"] = ROWS_035
    expected["operations"]["discovery"]["sections"][0]["items"]["collection"] = POSTERS_035
    if json.dumps(expected, sort_keys=True) != json.dumps(manifest, sort_keys=True):
        raise SystemExit("AniWorld 0.3.5 changes more than the two reviewed selectors")
    path = root / "VireoCore/Tests/VireoCoreTests/DynamicMediaPolicyTests.swift"
    source = path.read_text()
    old = '''            "aniworld-expansion": [
                "29452d11051e21263d4cf344b8020099aecb000976120ce730f31326fe5c0e66"
            ]'''
    new = old.replace('e66"\n', 'e66",\n                "' + REVIEWED_035_SHA + '"\n')
    if source.count(old) != 1 or new == old:
        raise SystemExit("Pinned AniWorld policy fixture changed; manual review required")
    path.write_text(source.replace(old, new))
    print("Added reviewed AniWorld 0.3.5 artifact hash; policy and feature assertions retained")
    raise SystemExit(0)

if hashlib.sha256(candidate).hexdigest() == REVIEWED_034_SHA:
    published_raw = (Path(__file__).resolve().parent.parent / "connectors/aniworld-expansion/releases"
                     / reviewed_sha / "connector.json").read_bytes()
    if hashlib.sha256(published_raw).hexdigest() != reviewed_sha:
        raise SystemExit("Published AniWorld 0.3.3 release bytes changed")
    published = json.loads(published_raw)
    if (manifest.get("id") != "aniworld-expansion" or manifest.get("familyID") != "aniworld-expansion"
            or manifest.get("version") != "0.3.4" or manifest.get("minimumAppVersion") != "2.0.36"
            or manifest.get("language") != "de" or published.get("version") != "0.3.3"
            or manifest.get("requiredEngineFeatures") != published.get("requiredEngineFeatures")
            or "bounded-mirrors-v1" not in manifest.get("requiredEngineFeatures", [])):
        raise SystemExit("AniWorld candidate differs from the reviewed 0.3.4 release")
    old_mirrors = published["operations"]["streams"]["mirrors"]
    expected_mirrors = []
    for variants, selector, base in BUTTONS_034:
        mirror = json.loads(json.dumps(old_mirrors[base]))
        mirror["variants"] = variants
        mirror["steps"][0]["extract"]["context"]["embed"]["selector"] = selector
        expected_mirrors.append(mirror)
    if len(old_mirrors) != 2 or manifest["operations"]["streams"] != {"mirrors": expected_mirrors}:
        raise SystemExit("AniWorld 0.3.4 mirrors are not the reviewed German Sub, English Sub and German Dub set")
    if any(m.get("finalMediaPolicy") != "public-https" or m.get("inputHosts") != ["aniworld.to"] for m in expected_mirrors):
        raise SystemExit("Reviewed AniWorld mirrors must keep public-https and the aniworld.to input host")
    if (published["operations"]["episodes"]["extract"]["collection"] != SEASON_TABS
            or published["operations"]["episodes"]["panels"]["variant"] != {"literal": "sub"}):
        raise SystemExit("Published AniWorld 0.3.3 episode panels changed")
    expected = json.loads(json.dumps(published))
    for key in ("version", "releaseNotes", "language"):
        expected[key] = manifest[key]
    expected["operations"]["episodes"]["extract"]["collection"] = COLLECTION_034
    expected["operations"]["episodes"]["panels"]["variant"] = VARIANT_034
    expected["operations"]["streams"] = {"mirrors": expected_mirrors}
    if json.dumps(expected, sort_keys=True) != json.dumps(manifest, sort_keys=True):
        raise SystemExit("AniWorld 0.3.4 changes more than the reviewed Dub panels and mirrors")
    path = root / "VireoCore/Tests/VireoCoreTests/DynamicMediaPolicyTests.swift"
    source = path.read_text()
    old = '''            "aniworld-expansion": [
                "29452d11051e21263d4cf344b8020099aecb000976120ce730f31326fe5c0e66"
            ]'''
    new = '''            "aniworld-expansion": [
                "29452d11051e21263d4cf344b8020099aecb000976120ce730f31326fe5c0e66",
                "''' + REVIEWED_034_SHA + '''"
            ]'''
    if source.count(old) != 1:
        raise SystemExit("Pinned AniWorld policy fixture changed; manual review required")
    path.write_text(source.replace(old, new))
    print("Added reviewed AniWorld 0.3.4 artifact hash; policy and feature assertions retained")
    raise SystemExit(0)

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
