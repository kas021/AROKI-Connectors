import XCTest
@testable import VireoCore

/// Deterministic fixture tests for the AnimeGG connector. Fixtures under
/// Fixtures/fixture-animegg-* are trimmed fragments of the real pages
/// captured live on 2026-07-28 (search, series, episode, embed).
/// Reviewed 1.1.2 contract (27 Dec 2026): Popular list page, labelled-episode filter, slug-safe
/// episode numbers and the Dub-show Sub guard; the other tests are unchanged.
///
/// Posters carry an explicit port (`https://vidcache.net:8161/static/<hash>/jpeg`);
/// they extract because the engine's runtime URL gate accepts explicit ports
/// on allowlisted hosts (the allowlist remains the security gate).
final class AnimeGGConnectorTests: XCTestCase {

    private var projectRoot: URL {
        URL(fileURLWithPath: #file)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
    }

    private func loadManifest() throws -> ConnectorManifest {
        let manifestData = try Data(contentsOf: projectRoot.appendingPathComponent("connectors/animegg.json"))
        return try ConnectorValidator.validate(manifestData: manifestData)
    }

    private func makeEngine(_ transport: StubTransport) throws -> ConnectorEngine {
        ConnectorEngine(manifest: try loadManifest(), transport: transport, retryDelays: [0])
    }

    func testAnimeGGConnectorValidates() throws {
        let manifest = try loadManifest()
        XCTAssertEqual(manifest.id, "animegg")
        XCTAssertEqual(manifest.familyID, "animegg")
        XCTAssertEqual(manifest.name, "AnimeGG")
        XCTAssertEqual(manifest.version, try XCTUnwrap(SemanticVersion("1.1.2")))
        XCTAssertEqual(manifest.releaseTrack, .stable)
        XCTAssertEqual(manifest.status, .active)
        XCTAssertEqual(manifest.operations.streams?.variants, [.sub, .dub])
        XCTAssertEqual(manifest.operations.streams?.playbackHeaders["referer"], "https://www.animegg.org/")
        XCTAssertEqual(manifest.operations.streams?.graph.count, 1,
                       "one intermediate step + the final embed step = bounded 2-request graph")
        XCTAssertEqual(manifest.operations.discovery?.sections.map(\.id), ["latest", "popular"])
    }

    /// 1.1.2: Popular reads AnimeGG's own /popular-series page, whose cards carry full names
    /// (the home-page box truncates them). Latest is unchanged.
    func testAnimeGGDiscoveryMapsOnlySeriesCards() async throws {
        let transport = StubTransport()
        try transport.routeJSON("https://www.animegg.org/releases", "fixture-animegg-releases.html")
        transport.route("https://www.animegg.org/popular-series", .success(status: 200, data: Data("""
        <!doctype html><html><body>
        <ul class="popanime cats">
          <li class="fea"><div class="img"><img src="https://vidcache.net:8161/static/boruto/jpeg"></div><div class="rightpop"><a href="/series/boruto-naruto-next-generations">Boruto: Naruto Next Generations</a></div></li>
          <li class="fea"><div class="img"><img src="https://vidcache.net:8161/static/one/jpeg"></div><div class="rightpop"><a href="/series/one-piece">One Piece</a></div></li>
        </ul>
        <ul class="popanime"><li><div class="rightpop"><a href="/series/naruto">Naruto</a></div></li></ul>
        </body></html>
        """.utf8)))
        let sections = try await makeEngine(transport).loadDiscovery()

        XCTAssertEqual(sections.map(\.id), ["latest", "popular"])
        XCTAssertEqual(sections[0].items.map(\.sourceID), ["liar-game", "victoria-of-many-faces"])
        XCTAssertEqual(sections[1].items.map(\.sourceID), ["boruto-naruto-next-generations", "one-piece"])
        XCTAssertEqual(sections[1].items[0].title, "Boruto: Naruto Next Generations", "full name, not the truncated box text")
        XCTAssertFalse(sections.flatMap(\.items).contains { $0.sourceID.contains("episode") })
        XCTAssertNil(sections[0].items[0].metadata.status,
                     "latest listing has no infoami block — status unavailable")
        XCTAssertNil(sections[1].items[0].metadata.status,
                     "popular listing has no infoami block — status unavailable")
    }

    /// 1.1.2: episode numbers come from the part after "-episode-", so digits in the show slug
    /// (Hunter x Hunter (2011)) no longer become the number; rows without a SUBBED or DUBBED label
    /// (no video on the site) are not listed; on a "(Dub)" show a SUBBED label is ignored.
    func testAnimeGGEpisodesNumbersAndLabels() async throws {
        let transport = StubTransport()
        transport.route("https://www.animegg.org/series/hunter-x-hunter-2011", .success(status: 200, data: Data("""
        <!doctype html><html><body><ul class="newmanga">
          <li><div><a href="/hunter-x-hunter-2011-episode-12" class="anm_det_pop"><strong>Hunter x Hunter (2011) 12</strong></a><a href="/hunter-x-hunter-2011-episode-12#subbed"><span class="btn-xs btn-subbed">SUBBED</span></a></div></li>
          <li><div><a href="/hunter-x-hunter-2011-episode-11" class="anm_det_pop"><strong>Hunter x Hunter (2011) 11</strong></a></div></li>
          <li><div><a href="/hunter-x-hunter-2011-episode-1" class="anm_det_pop"><strong>Hunter x Hunter (2011) 1</strong></a><a href="/hunter-x-hunter-2011-episode-1#subbed"><span class="btn-xs btn-subbed">SUBBED</span></a><a href="/hunter-x-hunter-2011-episode-1#dubbed"><span class="btn-xs btn-dubbed">DUBBED</span></a></div></li>
        </ul></body></html>
        """.utf8)))
        transport.route("https://www.animegg.org/series/pokemon-2019-dub", .success(status: 200, data: Data("""
        <!doctype html><html><body><ul class="newmanga">
          <li><div><a href="/pokemon-2019-dub-episode-3" class="anm_det_pop"><strong>Pokemon (2019) (Dub) 3</strong></a><a href="/pokemon-2019-dub-episode-3#dubbed"><span class="btn-xs btn-dubbed">DUBBED</span></a></div></li>
          <li><div><a href="/pokemon-2019-dub-episode-2" class="anm_det_pop"><strong>Pokemon (2019) (Dub) 2</strong></a><a href="/pokemon-2019-dub-episode-2#subbed"><span class="btn-xs btn-subbed">SUBBED</span></a></div></li>
        </ul></body></html>
        """.utf8)))
        let engine = try makeEngine(transport)

        let hunter = try await engine.seasons(titleID: "hunter-x-hunter-2011", sharedID: nil).flatMap(\.episodes)
        XCTAssertEqual(hunter.map(\.id), ["hunter-x-hunter-2011-episode-1", "hunter-x-hunter-2011-episode-12"],
                       "the unlabelled episode 11 is not listed")
        XCTAssertEqual(hunter.map(\.episodeNumber), [1, 12])
        XCTAssertEqual(hunter.map(\.availableVariants), [[.dub, .sub], [.sub]])

        let dubShow = try await engine.seasons(titleID: "pokemon-2019-dub", sharedID: nil).flatMap(\.episodes)
        XCTAssertEqual(dubShow.map(\.id), ["pokemon-2019-dub-episode-3"], "a SUBBED-only row on a Dub show is not listed")
        XCTAssertEqual(dubShow.map(\.episodeNumber), [3])
        XCTAssertEqual(dubShow.map(\.availableVariants), [[.dub]])
    }

    /// 1.1.2: on a "(Dub)" show's episode page a SUBBED tab is never used, so Sub fails before
    /// any embed request while Dub still resolves.
    func testAnimeGGDubShowNeverServesItsSubbedTab() async throws {
        let transport = StubTransport()
        transport.route("https://www.animegg.org/pokemon-2019-dub-episode-3", .success(status: 200, data: Data("""
        <!doctype html><html><body><div class="titleep"><a href="/series/pokemon-2019-dub">Pokemon (2019) (Dub)</a></div>
        <ul id="videos"><li><a data-id="25881" data-version="subbed">SUBBED</a></li><li><a data-id="25882" data-version="dubbed">DUBBED</a></li></ul>
        </body></html>
        """.utf8)))
        try transport.routeJSON("https://www.animegg.org/embed/25882", "fixture-animegg-embed-dub.html")
        let engine = try makeEngine(transport)

        do {
            _ = try await engine.streams(titleID: "pokemon-2019-dub", episodeID: "pokemon-2019-dub-episode-3", variant: .sub)
            XCTFail("a Dub show must not serve its SUBBED tab")
        } catch let error as EngineError {
            guard case .parse = error else { return XCTFail("expected .parse, got \(error)") }
        }
        let dub = try await engine.streams(titleID: "pokemon-2019-dub", episodeID: "pokemon-2019-dub-episode-3", variant: .dub)
        XCTAssertEqual(dub.map(\.url.absoluteString),
                       ["https://www.animegg.org/play/235488/video.mp4?for=101785239533626"])
        XCTAssertEqual(transport.requestedURLs, [
            "https://www.animegg.org/pokemon-2019-dub-episode-3",
            "https://www.animegg.org/pokemon-2019-dub-episode-3",
            "https://www.animegg.org/embed/25882",
        ])
    }

    /// Search: collection is the result anchors themselves; sourceID comes
    /// from the element's OWN href (SwiftSoup's scoped select includes the
    /// root element when it matches — verified here against the real markup).
    func testAnimeGGSearchMapsResults() async throws {
        let transport = StubTransport()
        try transport.routeJSON("https://www.animegg.org/search?q=naruto", "fixture-animegg-search.html")
        let engine = try makeEngine(transport)

        let results = try await engine.search(query: "naruto", page: 1)
        XCTAssertEqual(results.count, 2)
        XCTAssertEqual(results[0].sourceID, "naruto", "own-element href minus the /series/ prefix")
        XCTAssertEqual(results[0].title, "Naruto")
        XCTAssertEqual(results[1].sourceID, "naruto-honoo-no-chuunin-shiken-naruto-vs-konohamaru-ova")
        XCTAssertEqual(results[1].title, "Naruto: Honoo no Chuunin Shiken! Naruto vs. Konohamaru!! (OVA)")
        XCTAssertEqual(results[0].posterURL?.absoluteString,
                       "https://vidcache.net:8161/static/cdc2259facb6289570e81a4e94bb5aa6dad298fc/jpeg",
                       "vidcache poster with explicit port extracts — port allowed on allowlisted hosts")
        XCTAssertEqual(results[1].posterURL?.absoluteString,
                       "https://vidcache.net:8161/static/15798e69144d74fbfc8c8fa02413faef1f212bfe/jpeg")
        // The published search mapping (unchanged since 1.1.1) declares no card metadata, so the
        // status shown in the page's infoami block is not read.
        XCTAssertNil(results[0].metadata.status)
        XCTAssertNil(results[1].metadata.status)
        XCTAssertEqual(transport.requestedURLs, ["https://www.animegg.org/search?q=naruto"])
    }

    /// Details from the series page: fattynav title, ptext synopsis, genre
    /// string list. No year (the page carries none).
    func testAnimeGGDetailsMapsFields() async throws {
        let transport = StubTransport()
        try transport.routeJSON("https://www.animegg.org/series/naruto", "fixture-animegg-series.html")
        let engine = try makeEngine(transport)

        let details = try await engine.details(titleID: "naruto")
        XCTAssertEqual(details.title, "Naruto")
        XCTAssertEqual(details.synopsis, "Before Naruto was born, a great demon fox had attacked the Hidden Leaf Village. A man known as the 4th Hokage sealed the demon inside the newly born Naruto, causing him to unknowingly grow up detested by his fellow villagers. Despite his lack of talent in many areas of ninjutsu, Naruto strives for only one goal: to gain the title of Hokage, the strongest ninja in his village. Desiring the respect he never received, Naruto works towards his dream with fellow friends Sasuke and Sakura and mentor Kakashi as they go through many trials and battles that come with being a ninja.")
        XCTAssertEqual(details.posterURL?.absoluteString,
                       "https://vidcache.net:8161/static/cdc2259facb6289570e81a4e94bb5aa6dad298fc/jpeg",
                       "vidcache poster with explicit port extracts — port allowed on allowlisted hosts")
        XCTAssertEqual(details.genres, ["Action", "Martial Arts", "Super Power", "Comedy", "Shounen"])
        XCTAssertNil(details.year, "the series page carries no year")
    }

    /// Episodes: one parent row counts once even though it contains separate
    /// subbed/dubbed links. The page lists newest-first; the app owns numeric
    /// ordering. Each row also declares its actual audio availability.
    func testAnimeGGEpisodesMapsRowsWithoutDuplicates() async throws {
        let transport = StubTransport()
        try transport.routeJSON("https://www.animegg.org/series/naruto", "fixture-animegg-series.html")
        let engine = try makeEngine(transport)

        let seasons = try await engine.seasons(titleID: "naruto", sharedID: nil)
        XCTAssertEqual(seasons.count, 1)
        let episodes = seasons[0].episodes
        XCTAssertEqual(episodes.map(\.id), ["naruto-episode-1", "naruto-episode-219", "naruto-episode-220"],
                       "exactly one row per episode — no #subbed/#dubbed duplicates — sorted numerically")
        XCTAssertEqual(episodes.map(\.episodeNumber), [1, 219, 220])
        XCTAssertEqual(episodes.map(\.title), ["Naruto 1", "Naruto 219", "Naruto 220"],
                       "title from the <strong> inside the anchor, never the i.anititle sibling")
        XCTAssertEqual(episodes.map(\.availableVariants), [
            [.dub, .sub], [.dub, .sub], [.dub, .sub]
        ])
    }

    /// Streams sub: episode page -> data-id of the subbed tab -> embed page
    /// og:video -> absolutized MP4 candidate, in exactly 2 requests, with the
    /// fixed Referer playback header.
    func testAnimeGGStreamsSubResolvesTwoStepGraph() async throws {
        let transport = StubTransport()
        try transport.routeJSON("https://www.animegg.org/naruto-episode-220", "fixture-animegg-episode.html")
        try transport.routeJSON("https://www.animegg.org/embed/25881", "fixture-animegg-embed-sub.html")
        let engine = try makeEngine(transport)

        let candidates = try await engine.streams(titleID: "naruto", episodeID: "naruto-episode-220", variant: .sub)
        XCTAssertEqual(candidates.map(\.url.absoluteString),
                       ["https://www.animegg.org/play/248322/video.mp4?for=101785239533269"],
                       "relative og:video content absolutized against the embed page URL")
        XCTAssertEqual(candidates[0].mediaType, .mp4, "inferred from the .mp4 extension")
        XCTAssertEqual(candidates[0].headers["referer"], "https://www.animegg.org/",
                       "fixed Referer playback header — vidcache 500s without it")
        XCTAssertEqual(transport.requestedURLs, [
            "https://www.animegg.org/naruto-episode-220",
            "https://www.animegg.org/embed/25881",
        ], "strictly linear: episode page -> embed page, in order, nothing else")
    }

    /// Streams dub: the dubbed tab carries a distinct data-id, so the graph
    /// resolves a distinct embed page and a distinct play URL.
    func testAnimeGGStreamsDubResolvesDistinctCandidate() async throws {
        let transport = StubTransport()
        try transport.routeJSON("https://www.animegg.org/naruto-episode-220", "fixture-animegg-episode.html")
        try transport.routeJSON("https://www.animegg.org/embed/25882", "fixture-animegg-embed-dub.html")
        let engine = try makeEngine(transport)

        let candidates = try await engine.streams(titleID: "naruto", episodeID: "naruto-episode-220", variant: .dub)
        XCTAssertEqual(candidates.map(\.url.absoluteString),
                       ["https://www.animegg.org/play/235488/video.mp4?for=101785239533626"],
                       "dub resolves its own media URL, never the sub one")
        XCTAssertEqual(candidates[0].mediaType, .mp4)
        XCTAssertEqual(candidates[0].headers["referer"], "https://www.animegg.org/")
        XCTAssertEqual(transport.requestedURLs, [
            "https://www.animegg.org/naruto-episode-220",
            "https://www.animegg.org/embed/25882",
        ])
    }

    /// An episode page with no dubbed tab, asked for dub: the missing
    /// context value aborts the graph BEFORE the embed request is dispatched
    /// — never a silent fall back to the subbed tab.
    func testAnimeGGStreamsDubUnavailableFailsBeforeSecondRequest() async throws {
        let transport = StubTransport()
        try transport.routeJSON("https://www.animegg.org/naruto-episode-219", "fixture-animegg-episode-nodub.html")
        let engine = try makeEngine(transport)

        do {
            _ = try await engine.streams(titleID: "naruto", episodeID: "naruto-episode-219", variant: .dub)
            XCTFail("expected failure when no dubbed tab exists")
        } catch let error as EngineError {
            guard case .parse = error else {
                return XCTFail("expected .parse, got \(error)")
            }
        }
        XCTAssertEqual(transport.requestedURLs, ["https://www.animegg.org/naruto-episode-219"],
                       "no dependent request dispatched, and no silent sub fallback")
    }

    /// Tab order is irrelevant: on a crafted page where the dubbed tab comes
    /// FIRST, the prefix match still picks the right data-id per variant.
    /// "subbed" does not start with "dub" and "dubbed" does not start with
    /// "sub", so the {variant} prefix selector can never cross-match.
    func testAnimeGGStreamsVariantSelectionIgnoresTabOrder() async throws {
        let transport = StubTransport()
        try transport.routeJSON("https://www.animegg.org/naruto-episode-1", "fixture-animegg-episode-dubfirst.html")
        try transport.routeJSON("https://www.animegg.org/embed/25881", "fixture-animegg-embed-sub.html")
        try transport.routeJSON("https://www.animegg.org/embed/25882", "fixture-animegg-embed-dub.html")
        let engine = try makeEngine(transport)

        let sub = try await engine.streams(titleID: "naruto", episodeID: "naruto-episode-1", variant: .sub)
        XCTAssertEqual(sub.map(\.url.absoluteString),
                       ["https://www.animegg.org/play/248322/video.mp4?for=101785239533269"],
                       "sub picks data-id 25881 even though the dubbed tab is listed first")

        let dub = try await engine.streams(titleID: "naruto", episodeID: "naruto-episode-1", variant: .dub)
        XCTAssertEqual(dub.map(\.url.absoluteString),
                       ["https://www.animegg.org/play/235488/video.mp4?for=101785239533626"],
                       "dub picks data-id 25882")
        XCTAssertEqual(transport.requestedURLs, [
            "https://www.animegg.org/naruto-episode-1",
            "https://www.animegg.org/embed/25881",
            "https://www.animegg.org/naruto-episode-1",
            "https://www.animegg.org/embed/25882",
        ], "each variant walks its own 2-request chain")
    }
}
