import XCTest
@testable import TheSharpEdge

/// Pasted recipe text → a draft for the editor. The server does the structuring;
/// these pin what the app sends, what it makes of the answer, and that a
/// device-hosted notebook says plainly that it cannot do this.
final class PasteImportTests: XCTestCase {

    private final class Stub: URLProtocol {
        nonisolated(unsafe) static var seen: URLRequest?
        nonisolated(unsafe) static var sentBody: Data?
        nonisolated(unsafe) static var reply = Data()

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
            let response = HTTPURLResponse(url: request.url!, statusCode: 200,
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

    func testADeviceHostedNotebookSaysItNeedsAServer() async {
        let directory = FileManager.default.temporaryDirectory
            .appendingPathComponent("paste-import-\(UUID().uuidString)")
        let local = LocalDataSource(store: LocalStore(directory: directory))
        do {
            _ = try await local.parseText(TextDraftRequest(text: String(repeating: "x", count: 40)))
            XCTFail("local mode has no line classifier and must say so")
        } catch APIError.localOnly(let what) {
            XCTAssertEqual(what, "Text import")
        } catch {
            XCTFail("unexpected error: \(error)")
        }
    }

    func testTooShortToBeARecipeIsNotSent() {
        XCTAssertFalse(PasteCaptureView.isReadable("   \n  "))
        XCTAssertFalse(PasteCaptureView.isReadable("2 eggs"))
        XCTAssertTrue(PasteCaptureView.isReadable("Pancakes\n2 eggs\n1 cup flour\nMix and fry."))
    }
}
