import XCTest
@testable import TheSharpEdge

/// Pasted recipe text → a draft for the editor. The device structures it; the server's
/// model is asked only for text the device could not read. These pin what is sent when
/// it is, what the app makes of the answer, and that a device-hosted notebook does the
/// whole job itself, gluten risks included.
final class PasteImportTests: XCTestCase {

    private final class Stub: URLProtocol {
        nonisolated(unsafe) static var seen: URLRequest?
        nonisolated(unsafe) static var sentBody: Data?
        nonisolated(unsafe) static var reply = Data()
        nonisolated(unsafe) static var status = 200

        override class func canInit(with request: URLRequest) -> Bool { true }
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
        override func startLoading() {
            Stub.seen = request
            if let stream = request.httpBodyStream {
                stream.open()
                var data = Data()
                var buffer = [UInt8](repeating: 0, count: 4096)
                while stream.hasBytesAvailable {
                    let n = stream.read(&buffer, maxLength: buffer.count)
                    if n <= 0 { break }
                    data.append(buffer, count: n)
                }
                stream.close()
                Stub.sentBody = data
            } else {
                Stub.sentBody = request.httpBody
            }
            let response = HTTPURLResponse(url: request.url!, statusCode: Stub.status,
                                           httpVersion: nil, headerFields: nil)!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: Stub.reply)
            client?.urlProtocolDidFinishLoading(self)
        }
        override func stopLoading() {}
    }

    private static let serverReply = """
    {"draft": {"title": "Harvest Baked Rigatoni", "meta": null, "base_yield": 1,
               "yield_word": "servings",
               "ingredients": [{"amount": 500, "unit": "g", "name": "rigatoni"},
                               {"amount": 50, "unit": "g", "name": "panko breadcrumbs"}],
               "steps": [{"text": "Simmer partly covered.", "timer_seconds": 900}],
               "notes": ["Seasoning: taste the sauce first."]},
     "source": null, "private": false,
     "gf_risks": [{"ingredient": "rigatoni", "term": "rigatoni",
                   "why": "wheat pasta unless explicitly GF"}]}
    """

    private func makeClient() -> APIClient {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [Stub.self]
        return APIClient(base: URL(string: "http://server.test:8010")!,
                         tokenProvider: { "test-token" },
                         session: URLSession(configuration: config))
    }

    override func setUp() {
        Stub.seen = nil
        Stub.sentBody = nil
        Stub.status = 200
        Stub.reply = Data(Self.serverReply.utf8)
    }

    func testSendsTheTextWithTheWriteToken() async throws {
        _ = try await makeClient().parseText(TextDraftRequest(text: "Harvest Baked Rigatoni\n500 g rigatoni"))

        let request = try XCTUnwrap(Stub.seen)
        XCTAssertEqual(request.httpMethod, "POST")
        XCTAssertEqual(request.url?.path, "/api/v1/recipes/parse-text")
        XCTAssertEqual(request.value(forHTTPHeaderField: "Authorization"), "Bearer test-token")
        let body = try XCTUnwrap(Stub.sentBody)
        let sent = try XCTUnwrap(JSONSerialization.jsonObject(with: body) as? [String: String])
        XCTAssertEqual(sent, ["text": "Harvest Baked Rigatoni\n500 g rigatoni"])
    }

    func testTheAnswerSeedsAPublicDraft() async throws {
        let result = try await makeClient().parseText(TextDraftRequest(text: String(repeating: "x", count: 40)))
        let create = result.toRecipeCreate(slug: "harvest-baked-rigatoni")

        XCTAssertEqual(create.title, "Harvest Baked Rigatoni")
        XCTAssertEqual(create.slug, "harvest-baked-rigatoni")
        XCTAssertEqual(create.ingredients.count, 2)
        XCTAssertEqual(create.steps.first?.timerSeconds, 900)
        // the cook's own text: not the private tier, and no source line
        XCTAssertFalse(create.isPrivate)
        XCTAssertNil(create.source)
        XCTAssertEqual(result.gfRisks?.count, 1)
    }

    private static let pasted = """
    Weeknight Rigatoni

    INGREDIENTS
    • 500 grams rigatoni
    • 450 grams mild Italian sausage, casings removed
    • 50 grams panko breadcrumbs

    STEPS
    1. Brown the sausage, breaking it up.
    2. Simmer partly covered. (15 minutes)
    3. Toss the cutlets in flour before frying.
    """

    func testADeviceHostedNotebookStructuresTheTextItself() async throws {
        let directory = FileManager.default.temporaryDirectory
            .appendingPathComponent("paste-import-\(UUID().uuidString)")
        let local = LocalDataSource(store: LocalStore(directory: directory))
        let result = try await local.parseText(TextDraftRequest(text: Self.pasted))

        XCTAssertEqual(result.draft.title, "Weeknight Rigatoni")
        XCTAssertEqual(result.draft.ingredients.map(\.name),
                       ["rigatoni", "mild Italian sausage, casings removed", "panko breadcrumbs"])
        XCTAssertEqual(result.draft.steps.count, 3)
        XCTAssertEqual(result.draft.steps[1].timerSeconds, 900)
        XCTAssertFalse(result.isPrivate)
        XCTAssertNil(result.source)
        // GF is load-bearing: with no server, the device names the risks itself,
        // in the rows and in the method.
        let flagged = Set((result.gfRisks ?? []).map(\.ingredient))
        XCTAssertTrue(flagged.contains("rigatoni"))
        XCTAssertTrue(flagged.contains("panko breadcrumbs"))
        XCTAssertTrue(flagged.contains("step 3"))
    }

    @MainActor private func makeCaching() -> CachingDataSource {
        CachingDataSource(upstream: makeClient(), state: OfflineState())
    }

    func testARegularRecipeNeverLeavesTheDevice() async throws {
        let result = try await makeCaching().parseText(TextDraftRequest(text: Self.pasted))
        XCTAssertNil(Stub.seen, "the deterministic pass was enough; the server was not asked")
        XCTAssertEqual(result.draft.ingredients.count, 3)
    }

    func testProseGoesToTheServersModel() async throws {
        let prose = "Sweat an onion in butter, add two cups of rice and stir until glossy."
        let result = try await makeCaching().parseText(TextDraftRequest(text: prose))
        XCTAssertEqual(Stub.seen?.url?.path, "/api/v1/recipes/parse-text")
        XCTAssertEqual(result.draft.title, "Harvest Baked Rigatoni")
    }

    func testAnOldOrAbsentServerStillLeavesWhatTheDeviceRead() async throws {
        Stub.status = 405
        // one ingredient row and a step: thin enough to ask, enough to keep
        let thin = "Buttered Rice\n2 cups rice\nCook covered until tender."
        let result = try await makeCaching().parseText(TextDraftRequest(text: thin))
        XCTAssertNotNil(Stub.seen)
        XCTAssertEqual(result.draft.title, "Buttered Rice")
        XCTAssertEqual(result.draft.ingredients.count, 1)
    }

    func testNothingReadAndNoServerIsAnError() async {
        Stub.status = 405
        do {
            _ = try await makeCaching().parseText(
                TextDraftRequest(text: "Caramelizing onions takes patience and a wide pan."))
            XCTFail("nothing was read and the server refused: that is an error, not an empty draft")
        } catch {}
    }

    func testTooShortToBeARecipeIsNotSent() {
        XCTAssertFalse(PasteCaptureView.isReadable("   \n  "))
        XCTAssertFalse(PasteCaptureView.isReadable("2 eggs"))
        XCTAssertTrue(PasteCaptureView.isReadable("Pancakes\n2 eggs\n1 cup flour\nMix and fry."))
    }
}
