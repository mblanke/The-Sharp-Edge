import XCTest
@testable import TheSharpEdge

/// An unreachable server (Tailscale off) must fail in seconds, not after the
/// system's 60 s default. Model-backed calls keep their longer waits.
final class APIClientTimeoutTests: XCTestCase {

    private final class Recorder: URLProtocol {
        nonisolated(unsafe) static var timeouts: [String: TimeInterval] = [:]
        nonisolated(unsafe) static var body = Data("[]".utf8)

        override class func canInit(with request: URLRequest) -> Bool { true }
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
        override func startLoading() {
            let key = "\(request.httpMethod ?? "GET") \(request.url?.path ?? "")"
            Recorder.timeouts[key] = request.timeoutInterval
            let response = HTTPURLResponse(url: request.url!, statusCode: 200,
                                           httpVersion: nil, headerFields: nil)!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: Recorder.body)
            client?.urlProtocolDidFinishLoading(self)
        }
        override func stopLoading() {}
    }

    private func makeClient() -> APIClient {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [Recorder.self]
        return APIClient(base: URL(string: "http://server.test:8010")!,
                         tokenProvider: { nil },
                         session: URLSession(configuration: config))
    }

    override func setUp() {
        Recorder.timeouts = [:]
        Recorder.body = Data("[]".utf8)
    }

    func testReadsGiveUpQuickly() async throws {
        let client = makeClient()
        _ = try await client.listRecipes()
        _ = try await client.health()
        XCTAssertEqual(Recorder.timeouts["GET /api/v1/recipes"], APIClient.readTimeout)
        XCTAssertEqual(Recorder.timeouts["GET /api/v1/healthz"], APIClient.readTimeout)
        XCTAssertLessThanOrEqual(APIClient.readTimeout, 15)
    }

    func testSearchKeepsItsLongerWait() async throws {
        _ = try await makeClient().search("beurre blanc", topK: 5, book: nil, fast: false)
        XCTAssertEqual(Recorder.timeouts["GET /api/v1/search"], APIClient.searchTimeout)
    }

    func testWritesKeepTheSystemDefault() async throws {
        _ = try? await makeClient().scale("goulash", target: 8)
        XCTAssertEqual(Recorder.timeouts["POST /api/v1/recipes/goulash/scale"], 60)
    }
}
