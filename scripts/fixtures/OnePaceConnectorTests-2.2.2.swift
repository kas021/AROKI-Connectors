import XCTest
@testable import VireoCore

/// Reviewed contract for One Pace 2.2.2 (requires Aroki 2.2.0).
///
/// 2.2.1 read two Pixeldrain lists through the native episode aggregation.
/// The site stopped publishing those lists, so 2.2.2 reads the episode cards
/// on the public watch page and resolves each play through that episode's own
/// 720p link, which redirects to the Pixeldrain file page. The pages below are
/// small synthetic copies of the real markup; no network is used.
final class OnePaceConnectorTests: XCTestCase {

    private var projectRoot: URL {
        URL(fileURLWithPath: #file)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
    }

    private func loadManifest() throws -> ConnectorManifest {
        let manifestData = try Data(contentsOf: projectRoot.appendingPathComponent("connectors/onepace.json"))
        return try ConnectorValidator.validate(manifestData: manifestData)
    }

    private static let watchURL = "https://onepace.net/en/watch"

    private static func link(_ id: String, _ type: String, _ res: String) -> String {
        "<li><a rel=\"noopener noreferrer\" target=\"_blank\" "
            + "href=\"/go/\(id)?lang=en&amp;type=\(type)&amp;res=\(res)\" class=\"group inline-block\">"
            + "<span class=\"sr-only\">Pixeldrain:</span> <span class=\"font-semibold underline\">\(res)p</span></a></li>"
    }

    private static func option(_ label: String, _ links: String) -> String {
        "<li class=\"grid break-inside-avoid\"><span class=\"min-w-0 text-lg/6\">"
            + "<span class=\"font-semibold\">\(label)</span><span class=\"text-gray-300\"></span></span>"
            + "<ul role=\"list\" class=\"col-start-2 flex\">\(links)</ul></li>"
    }

    /// One episode card, shaped like the cards on the watch page.
    private static func card(id: String, number: String, title: String, still: String, options: String) -> String {
        "<li aria-labelledby=\"h-\(id)\" id=\"\(id)\" value=\"\(Int(number) ?? 0)\" "
            + "class=\"px-6 scroll-mt-(--timeline-navigator-height) py-6\">"
            + "<div class=\"flex flex-col\"><div class=\"shrink-0\">"
            + "<img alt=\"\" loading=\"lazy\" width=\"1920\" height=\"1080\" class=\"w-full\" "
            + "src=\"/_next/image?url=%2F_next%2Fstatic%2Fmedia%2F\(still).jpg&amp;w=3840&amp;q=75\"/></div>"
            + "<div class=\"min-w-0 flex-1\"><h3 id=\"h-\(id)\" class=\"font-display\">"
            + "<a href=\"#\(id)\" class=\"group\"><strong class=\"tabular-nums\">\(number)"
            + "<span class=\"sr-only\">:</span></strong> <!-- -->\(title)<!-- --> </a></h3>"
            + "<p class=\"mt-2\">Episode summary.</p></div></div>"
            + "<ul role=\"list\" class=\"mt-6 grid\" aria-label=\"Watch and download options\">\(options)</ul></li>"
    }

    private static let watchPage: Data = {
        let both = option("English Subtitles", link("romance-dawn-01", "sub", "480") + link("romance-dawn-01", "sub", "720"))
            + option("English Dub", link("romance-dawn-01", "dub", "480") + link("romance-dawn-01", "dub", "720"))
        let subOnly = option("English Subtitles", link("post-war-08", "sub", "480") + link("post-war-08", "sub", "720"))
        // A card with no 720p English Sub link must not become an episode.
        let lowOnly = option("English Subtitles", link("egghead-99", "sub", "480"))
        let html = "<!DOCTYPE html><html lang=\"en\"><head>"
            + "<title>One Pace — The Definitive One Piece Viewing Experience</title>"
            + "<meta name=\"description\" content=\"A fan-made recut of One Piece with a tighter pace.\"/>"
            + "<meta property=\"og:image\" content=\"https://onepace.net/_next/static/media/logo.svg\"/>"
            + "<meta property=\"og:image\" content=\"https://onepace.net/_next/static/media/logo.png\"/>"
            + "</head><body><main class=\"mx-auto\"><h2 class=\"font-display\">Romance Dawn</h2><ol>"
            + card(id: "romance-dawn-01", number: "01", title: "ROMANCE DAWN, ~The Dawn of an Adventure~",
                   still: "romance-dawn-01", options: both)
            + card(id: "post-war-08", number: "08", title: "The New Era", still: "post-war-08", options: subOnly)
            + card(id: "egghead-99", number: "99", title: "Not Released Yet", still: "egghead-99", options: lowOnly)
            + "</ol></main></body></html>"
        return Data(html.utf8)
    }()

    /// The Pixeldrain file page that an episode link redirects to.
    private static func filePage(id: String, name: String) -> Data {
        let html = "<!DOCTYPE html><html><head><title>\(name) ~ pixeldrain</title></head><body>\n"
            + "\t\t<script>\n"
            + "\t\t\twindow.api_endpoint = '\\/api';\n"
            + "\t\t\twindow.viewer_data = {\"type\":\"file\",\"api_response\":{\"id\":\"\(id)\",\"name\":\"\(name)\","
            + "\"size\":471243186,\"mime_type\":\"video/mp4\",\"thumbnail_href\":\"/file/\(id)/thumbnail\","
            + "\"can_download\":true,\"allow_video_player\":true},\"embedded\":false,\"theme_uri\":\"/theme.css\"};\n"
            + "\t\t\twindow.user_authenticated =  false ;\n"
            + "\t\t</script>\n</body></html>"
        return Data(html.utf8)
    }

    private func routedTransport() throws -> StubTransport {
        let transport = StubTransport()
        for url in [Self.watchURL, Self.watchURL + "?q=one", Self.watchURL + "?q=naruto",
                    Self.watchURL + "?titleID=one-pace"] {
            transport.route(url, .success(status: 200, data: Self.watchPage))
        }
        transport.route("https://onepace.net/go/romance-dawn-01?lang=en&type=sub&res=720",
                        .redirect(via: [try XCTUnwrap(URL(string: "https://pixeldrain.com/u/subFile01"))],
                                  thenStatus: 200,
                                  data: Self.filePage(id: "subFile01", name: "Romance Dawn 01 [720p][En Sub].mp4")))
        transport.route("https://onepace.net/go/romance-dawn-01?lang=en&type=dub&res=720",
                        .redirect(via: [try XCTUnwrap(URL(string: "https://pixeldrain.com/u/dubFile01"))],
                                  thenStatus: 200,
                                  data: Self.filePage(id: "dubFile01", name: "Romance Dawn 01 [720p][En Dub].mp4")))
        transport.route("https://onepace.net/go/post-war-08?lang=en&type=sub&res=720",
                        .redirect(via: [try XCTUnwrap(URL(string: "https://pixeldrain.com/u/subFile08"))],
                                  thenStatus: 200,
                                  data: Self.filePage(id: "subFile08", name: "Post-War 08 [720p][En Sub].mp4")))
        // The site answers a link it does not have by returning to the watch page.
        transport.route("https://onepace.net/go/post-war-08?lang=en&type=dub&res=720",
                        .redirect(via: [try XCTUnwrap(URL(string: Self.watchURL))],
                                  thenStatus: 200, data: Self.watchPage))
        transport.route("https://onepace.net/go/no-such-episode?lang=en&type=sub&res=720",
                        .redirect(via: [try XCTUnwrap(URL(string: Self.watchURL))],
                                  thenStatus: 200, data: Self.watchPage))
        return transport
    }

    func testOnePaceConnectorValidates() throws {
        let manifest = try loadManifest()
        XCTAssertEqual(manifest.id, "onepace")
        XCTAssertEqual(manifest.version.description, "2.2.2")
        XCTAssertEqual(manifest.minimumAppVersion.description, "2.2.0")
        XCTAssertEqual(manifest.allowedHosts.map(\.pattern).sorted(),
                       ["onepace.net", "pixeldrain.com", "pixeldrain.net", "www.onepace.net"],
                       "the host list is unchanged from 2.2.1")
        let sections = try XCTUnwrap(manifest.operations.discovery?.sections)
        XCTAssertEqual(sections.count, 1)
        XCTAssertEqual(sections[0].id, "one-pace")
        XCTAssertEqual(sections[0].request.urlTemplate, Self.watchURL,
                       "the title shelf reads the public watch page")
        XCTAssertNil(manifest.operations.episodeAggregation,
                     "the retired Pixeldrain lists are no longer read")
        XCTAssertEqual(manifest.operations.episodes?.request.urlTemplate,
                       Self.watchURL + "?titleID={titleID}")
        let streams = try XCTUnwrap(manifest.operations.streams)
        XCTAssertEqual(streams.variants, [.sub, .dub])
        XCTAssertEqual(streams.finalMediaURLPolicy, .allowlisted)
        XCTAssertTrue(streams.graph.isEmpty)
        XCTAssertTrue(streams.mirrors.isEmpty)
    }

    func testOnePaceTitleShelfSearchAndDetails() async throws {
        let transport = try routedTransport()
        let engine = ConnectorEngine(manifest: try loadManifest(), transport: transport, retryDelays: [0])

        let sections = try await engine.loadDiscovery()
        XCTAssertEqual(sections.count, 1)
        XCTAssertEqual(sections[0].items.count, 1)
        XCTAssertEqual(sections[0].items[0].title, "One Piece (One Pace)")
        XCTAssertEqual(sections[0].items[0].sourceID, "one-pace")

        let found = try await engine.search(query: "one", page: 1)
        XCTAssertEqual(found.count, 1)
        XCTAssertEqual(found[0].title, "One Piece (One Pace)")
        XCTAssertEqual(found[0].sourceID, "one-pace")
        let unrelated = try await engine.search(query: "naruto", page: 1)
        XCTAssertTrue(unrelated.isEmpty, "a query that is not in the title returns nothing")

        let details = try await engine.details(titleID: "one-pace")
        XCTAssertEqual(details.title, "One Pace")
        XCTAssertEqual(details.synopsis, "A fan-made recut of One Piece with a tighter pace.")
        XCTAssertEqual(details.posterURL?.absoluteString, "https://onepace.net/_next/static/media/logo.png")
    }

    func testOnePaceEpisodesComeFromTheWatchPageCards() async throws {
        let transport = try routedTransport()
        let engine = ConnectorEngine(manifest: try loadManifest(), transport: transport, retryDelays: [0])

        let details = try await engine.details(titleID: "one-pace")
        let seasons = try await engine.seasons(titleID: "one-pace", sharedID: details.sharedID)
        XCTAssertEqual(seasons.count, 1)
        let episodes = seasons[0].episodes
        XCTAssertEqual(episodes.map(\.id), ["romance-dawn-01", "post-war-08"],
                       "a card without a 720p English Sub link is not an episode")
        let firstTitle = try XCTUnwrap(episodes[0].title)
        let secondTitle = try XCTUnwrap(episodes[1].title)
        XCTAssertTrue(firstTitle.contains("ROMANCE DAWN, ~The Dawn of an Adventure~"), firstTitle)
        XCTAssertTrue(secondTitle.contains("The New Era"), secondTitle)
        XCTAssertEqual(Set(episodes[0].availableVariants), Set([.sub, .dub]))
        XCTAssertEqual(episodes[1].availableVariants, [.sub],
                       "Dub is offered only where the site lists an English Dub")
        XCTAssertEqual(episodes[0].thumbnailURL?.host, "onepace.net")
        XCTAssertFalse(transport.requestedURLs.contains { $0.contains("pixeldrain") },
                       "listing episodes never contacts the file host")
    }

    func testOnePaceStreamsFollowTheEpisodeLinkToThePixeldrainFile() async throws {
        let transport = try routedTransport()
        let engine = ConnectorEngine(manifest: try loadManifest(), transport: transport, retryDelays: [0])

        let sub = try await engine.streams(titleID: "one-pace", episodeID: "romance-dawn-01", variant: .sub)
        XCTAssertEqual(sub.count, 1)
        XCTAssertEqual(sub[0].url.absoluteString, "https://pixeldrain.com/api/file/subFile01")
        XCTAssertEqual(sub[0].headers["referer"], "https://pixeldrain.com/")
        XCTAssertEqual(sub[0].mediaType, .mp4)

        let dub = try await engine.streams(titleID: "one-pace", episodeID: "romance-dawn-01", variant: .dub)
        XCTAssertEqual(dub.count, 1)
        XCTAssertEqual(dub[0].url.absoluteString, "https://pixeldrain.com/api/file/dubFile01")

        let other = try await engine.streams(titleID: "one-pace", episodeID: "post-war-08", variant: .sub)
        XCTAssertEqual(other.map(\.url.absoluteString), ["https://pixeldrain.com/api/file/subFile08"])

        XCTAssertTrue(transport.requestedURLs.contains("https://onepace.net/go/romance-dawn-01?lang=en&type=sub&res=720"))
        XCTAssertTrue(transport.requestedURLs.contains("https://onepace.net/go/romance-dawn-01?lang=en&type=dub&res=720"))
        XCTAssertTrue(transport.requestedURLs.allSatisfy { $0.hasPrefix("https://onepace.net/go/") },
                      "one request per play, to the episode's own link")
    }

    /// A link the site does not have returns to the watch page. That page has
    /// no file record, so the play fails; it never yields another episode.
    func testOnePaceMissingDubOrUnknownEpisodeFails() async throws {
        let transport = try routedTransport()
        let engine = ConnectorEngine(manifest: try loadManifest(), transport: transport, retryDelays: [0])

        for (episodeID, variant) in [("post-war-08", AudioVariant.dub), ("no-such-episode", AudioVariant.sub)] {
            do {
                let candidates = try await engine.streams(titleID: "one-pace", episodeID: episodeID, variant: variant)
                XCTFail("expected a failure for \(episodeID), got \(candidates.map(\.url.absoluteString))")
            } catch is EngineError {
                // Expected: a typed engine failure, not a stream.
            }
        }
    }
}
