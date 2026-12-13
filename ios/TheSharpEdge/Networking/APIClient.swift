import Foundation

/// Live backend client. Bearer token is attached ONLY to write routes (POST/PUT recipes);
/// reads, scale, search, and ask are unauthenticated (the stack sits behind Tailscale).
final class APIClient: DataSource {
    private let base: URL
    private let endpoints: Endpoints
    private let tokenProvider: () -> String?
    private let session: URLSession

    init(base: URL, tokenProvider: @escaping () -> String?, session: URLSession = .shared) {
        self.base = base
        self.endpoints = Endpoints(base: base)
        self.tokenProvider = tokenProvider
        self.session = session
    }

    /// How long a plain read may sit idle before the app gives up on the server.
    static let readTimeout: TimeInterval = 10
    /// Library search waits on retrieval and reranking on Atlas.
    static let searchTimeout: TimeInterval = 60

    // MARK: - Core

    private func request(_ url: URL?, method: String = "GET", authed: Bool = false, body: Data? = nil) throws -> URLRequest {
        guard let url else { throw APIError.badURL }
        var req = URLRequest(url: url)
        req.httpMethod = method
        // Reads are small database lookups. With the system default (60 s) a phone
        // whose Tailscale is off spins for a minute before saying the server is
        // unreachable. Writes and model-backed calls keep the default or set their own.
        if method == "GET" { req.timeoutInterval = Self.readTimeout }
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        if let body {
            req.httpBody = body
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        if authed, let token = tokenProvider(), !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        return req
    }

    private func run<T: Decodable>(_ req: URLRequest, as type: T.Type) async throws -> T {
        let (data, _) = try await perform(req)
        do {
            return try JSONCoding.decoder.decode(T.self, from: data)
        } catch {
            throw APIError.decoding(String(describing: error))
        }
    }

    private func perform(_ req: URLRequest) async throws -> (Data, HTTPURLResponse) {
        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await session.data(for: req)
        } catch {
            throw APIError.transport(error.localizedDescription)
        }
        guard let http = response as? HTTPURLResponse else {
            throw APIError.transport("No HTTP response")
        }
        guard (200..<300).contains(http.statusCode) else {
            throw mapError(status: http.statusCode, data: data)
        }
        return (data, http)
    }

    private func mapError(status: Int, data: Data) -> APIError {
        let detail = (try? JSONCoding.decoder.decode(ProblemDetail.self, from: data))?.detail
        switch status {
        case 401: return .unauthorized
        case 404: return .notFound
        // Create only: the slug is already taken. Fixable inline, so it gets its own case.
        case 409: return .slugTaken(detail ?? "That slug is already in use.")
        case 502: return .atlasDown
        default: return .server(status: status, detail: detail)
        }
    }

    // MARK: - Recipes

    func listRecipes() async throws -> [RecipeCard] {
        try await run(request(endpoints.recipes(status: "active")), as: [RecipeCard].self)
    }

    func recipe(_ slug: String) async throws -> RecipeFull {
        try await run(request(endpoints.recipe(slug)), as: RecipeFull.self)
    }

    func versions(_ slug: String) async throws -> [VersionSummary] {
        try await run(request(endpoints.versions(slug)), as: [VersionSummary].self)
    }

    func version(_ slug: String, _ n: Int) async throws -> VersionOut {
        try await run(request(endpoints.version(slug, n)), as: VersionOut.self)
    }

    func restoreVersion(_ slug: String, _ n: Int) async throws -> RecipeFull {
        try await run(request(endpoints.restoreVersion(slug, n), method: "POST", authed: true),
                      as: RecipeFull.self)
    }

    func scale(_ slug: String, target: Int) async throws -> ScaleResponse {
        let body = try JSONCoding.encoder.encode(ScaleRequest(targetYield: target))
        return try await run(request(endpoints.scale(slug), method: "POST", body: body), as: ScaleResponse.self)
    }

    func updateRecipe(_ slug: String, _ payload: RecipeUpdate) async throws -> RecipeFull {
        let body = try JSONCoding.encoder.encode(payload)
        return try await run(request(endpoints.recipe(slug), method: "PUT", authed: true, body: body), as: RecipeFull.self)
    }

    func createRecipe(_ payload: RecipeCreate) async throws -> RecipeFull {
        let body = try JSONCoding.encoder.encode(payload)
        return try await run(request(endpoints.createRecipe(), method: "POST", authed: true, body: body), as: RecipeFull.self)
    }

    // MARK: - Shopping list

    func shoppingList() async throws -> [ShoppingItem] {
        try await run(request(endpoints.shopping()), as: ShoppingList.self).items
    }

    /// Plain text for the share sheet — AnyList, Notes and Reminders all accept it.
    func shoppingText() async throws -> String {
        guard let url = endpoints.shoppingText() else { throw APIError.badURL }
        var req = URLRequest(url: url)
        req.setValue("text/plain", forHTTPHeaderField: "Accept")
        let (data, _) = try await perform(req)
        return String(data: data, encoding: .utf8) ?? ""
    }

    func addToShopping(_ slug: String, targetYield: Int?) async throws -> [ShoppingItem] {
        let body = try JSONCoding.encoder.encode(ShoppingAdd(slug: slug, targetYield: targetYield))
        return try await run(request(endpoints.shoppingAdd(), method: "POST", authed: true, body: body),
                             as: ShoppingList.self).items
    }

    func setShoppingChecked(_ id: UUID, _ checked: Bool) async throws -> ShoppingItem {
        let body = try JSONCoding.encoder.encode(ShoppingToggle(checked: checked))
        return try await run(request(endpoints.shoppingItem(id), method: "PATCH", authed: true, body: body),
                             as: ShoppingItem.self)
    }

    func removeShoppingItem(_ id: UUID) async throws {
        _ = try await perform(request(endpoints.shoppingItem(id), method: "DELETE", authed: true))
    }

    func removeShoppingItems(_ ids: [UUID]) async throws {
        guard !ids.isEmpty else { return }
        let body = try JSONCoding.encoder.encode(["ids": ids.map { $0.uuidString.lowercased() }])
        _ = try await perform(request(endpoints.shoppingDelete(), method: "POST", authed: true, body: body))
    }

    func clearShopping(checkedOnly: Bool) async throws {
        _ = try await perform(request(endpoints.shoppingClear(checkedOnly: checkedOnly),
                                      method: "DELETE", authed: true))
    }

    // MARK: - Meal plan

    func weekPlan(_ week: String?) async throws -> WeekPlan {
        try await run(request(endpoints.plan(week: week)), as: WeekPlan.self)
    }

    func planUpsert(_ entry: PlanEntryCreate) async throws -> WeekPlan {
        let body = try JSONCoding.encoder.encode(entry)
        return try await run(request(endpoints.plan(week: nil), method: "POST", authed: true, body: body),
                             as: WeekPlan.self)
    }

    func planRemove(_ id: UUID) async throws -> WeekPlan {
        try await run(request(endpoints.planEntry(id), method: "DELETE", authed: true), as: WeekPlan.self)
    }

    func planPushToShopping(week: String) async throws -> [ShoppingItem] {
        try await run(request(endpoints.planShopping(week: week), method: "POST", authed: true),
                      as: ShoppingList.self).items
    }

    // MARK: - Parse helpers (unauthenticated)

    func parseIngredients(_ lines: [String], lang: CaptureLanguage) async throws -> [Ingredient] {
        let body = try JSONCoding.encoder.encode(ParseIngredientsRequest(lines: lines, lang: lang.rawValue))
        let res = try await run(request(endpoints.parseIngredients(), method: "POST", body: body),
                                as: ParseIngredientsResponse.self)
        return res.ingredients
    }

    /// Photo upload gets its own session. The shared one is tuned for small,
    /// quick JSON calls; a multi-hundred-KB body over Tailscale needs to wait for
    /// connectivity rather than fail, and to allow cellular and low-data modes.
    private static let uploadSession: URLSession = {
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 300
        config.timeoutIntervalForResource = 600
        config.waitsForConnectivity = true
        config.allowsExpensiveNetworkAccess = true
        config.allowsConstrainedNetworkAccess = true
        return URLSession(configuration: config)
    }()

    /// A library passage -> a notebook draft. Review-first: nothing is saved here.
    func parsePassage(_ req: PassageDraftRequest) async throws -> PassageDraft {
        let body = try JSONCoding.encoder.encode(req)
        return try await run(request(endpoints.parsePassage(), method: "POST", authed: true, body: body),
                             as: PassageDraft.self)
    }

    /// Pasted recipe text -> a notebook draft. Review-first, like every importer.
    func parseText(_ req: TextDraftRequest) async throws -> PassageDraft {
        let body = try JSONCoding.encoder.encode(req)
        return try await run(request(endpoints.parseText(), method: "POST", authed: true, body: body),
                             as: PassageDraft.self)
    }

    func parsePhoto(_ jpeg: Data) async throws -> PhotoDraft {
        try await upload(endpoints.parsePhoto(), field: "photo", jpegs: [jpeg], as: PhotoDraft.self)
    }

    func drafts() async throws -> [RecipeCard] {
        try await run(request(endpoints.recipes(status: "draft")), as: [RecipeCard].self)
    }

    func importLinks(_ urls: [String]) async throws -> BatchResult {
        try await run(request(endpoints.importBatch(), method: "POST", authed: true,
                              body: try JSONCoding.encoder.encode(["urls": urls])),
                      as: BatchResult.self)
    }

    func importPhotos(_ jpegs: [Data]) async throws -> BatchResult {
        try await upload(endpoints.importBatchPhotos(), field: "photos", jpegs: jpegs, as: BatchResult.self)
    }

    /// JPEGs as multipart parts under one field name, streamed.
    private func upload<T: Decodable>(_ url: URL?, field: String, jpegs: [Data], as type: T.Type) async throws -> T {
        guard let url else { throw APIError.badURL }
        let boundary = "sharp-edge-\(UUID().uuidString)"
        var body = Data()
        for (i, jpeg) in jpegs.enumerated() {
            body.append(Data("--\(boundary)\r\n".utf8))
            body.append(Data("Content-Disposition: form-data; name=\"\(field)\"; filename=\"page-\(i + 1).jpg\"\r\n".utf8))
            body.append(Data("Content-Type: image/jpeg\r\n\r\n".utf8))
            body.append(jpeg)
            body.append(Data("\r\n".utf8))
        }
        body.append(Data("--\(boundary)--\r\n".utf8))

        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        req.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        if let token = tokenProvider(), !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        // The first read after idle waits for the vision model to load; a batch reads
        // each page in turn, about 15 s apiece.
        req.timeoutInterval = 300 + 20 * Double(max(jpegs.count - 1, 0))

        let data: Data
        let response: URLResponse
        do {
            // upload(for:from:) streams the body, unlike data(for:) with httpBody.
            (data, response) = try await Self.uploadSession.upload(for: req, from: body)
        } catch {
            throw APIError.transport(error.localizedDescription)
        }
        guard let http = response as? HTTPURLResponse else {
            throw APIError.transport("No HTTP response")
        }
        guard (200..<300).contains(http.statusCode) else {
            throw mapError(status: http.statusCode, data: data)
        }
        do {
            return try JSONCoding.decoder.decode(T.self, from: data)
        } catch {
            throw APIError.decoding(String(describing: error))
        }
    }

    func translate(_ body: TranslateRequest) async throws -> TranslateResponse {
        try await run(request(endpoints.translate(), method: "POST", authed: true,
                              body: try JSONCoding.encoder.encode(body)),
                      as: TranslateResponse.self)
    }

    func translation(_ slug: String, lang: String) async throws -> RecipeTranslation {
        try await run(request(endpoints.translation(slug, lang)), as: RecipeTranslation.self)
    }

    func makeTranslation(_ slug: String, lang: String) async throws -> RecipeTranslation {
        var req = try request(endpoints.translation(slug, lang), method: "POST", authed: true)
        // The big local model is worth waiting for once; the result is cached.
        req.timeoutInterval = 300
        return try await run(req, as: RecipeTranslation.self)
    }

    func slug(for title: String) async throws -> SlugResponse {
        let body = try JSONCoding.encoder.encode(SlugRequest(title: title))
        return try await run(request(endpoints.parseSlug(), method: "POST", body: body), as: SlugResponse.self)
    }

    func category(for spoken: String, lang: CaptureLanguage) async throws -> String? {
        let body = try JSONCoding.encoder.encode(CategoryRequest(spoken: spoken, lang: lang.rawValue))
        return try await run(request(endpoints.parseCategory(), method: "POST", body: body),
                             as: CategoryResponse.self).category
    }

    // MARK: - Library / search / conversations

    /// RFC-7807 `detail`, when the server sent one.
    private static func problemDetail(_ data: Data) -> String? {
        (try? JSONCoding.decoder.decode(ProblemDetail.self, from: data))?.detail
    }

    func sourcePage(path: String, page: Int) async throws -> Data {
        var comps = URLComponents(url: base.appendingPathComponent("api/v1/library/source"),
                                  resolvingAgainstBaseURL: false)
        comps?.queryItems = [URLQueryItem(name: "path", value: path),
                             URLQueryItem(name: "page", value: String(page))]
        guard let url = comps?.url else { throw APIError.badURL }
        var req = URLRequest(url: url)
        if let token = tokenProvider(), !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        do {
            let (data, response) = try await URLSession.shared.data(for: req)
            guard let http = response as? HTTPURLResponse else { throw APIError.transport("No response") }
            guard (200..<300).contains(http.statusCode) else {
                if http.statusCode == 401 { throw APIError.unauthorized }
                if http.statusCode == 404 {
                    throw APIError.server(status: 404, detail: Self.problemDetail(data)
                        ?? "That page isn't available.")
                }
                throw APIError.server(status: http.statusCode, detail: Self.problemDetail(data))
            }
            return data
        } catch let error as APIError {
            throw error
        } catch {
            throw APIError.transport(error.localizedDescription)
        }
    }

    func search(_ q: String, topK: Int, book: String?, fast: Bool) async throws -> [ChunkOut] {
        var req = try request(endpoints.search(q: q, topK: topK, book: book, fast: fast))
        req.timeoutInterval = Self.searchTimeout
        return try await run(req, as: [ChunkOut].self)
    }

    // MARK: - The kitchen

    func diners() async throws -> [Diner] { try await run(request(endpoints.diners()), as: [Diner].self) }
    func saveDiner(id: UUID?, _ body: DinerIn) async throws -> Diner {
        let data = try JSONCoding.encoder.encode(body)
        let req = try id.map { try request(endpoints.diner($0), method: "PUT", authed: true, body: data) }
            ?? request(endpoints.diners(), method: "POST", authed: true, body: data)
        return try await run(req, as: Diner.self)
    }
    func deleteDiner(_ id: UUID) async throws {
        _ = try await perform(request(endpoints.diner(id), method: "DELETE", authed: true))
    }
    func pantry() async throws -> [PantryItem] { try await run(request(endpoints.pantry()), as: [PantryItem].self) }
    func pantryAdd(_ names: [String]) async throws -> [PantryItem] {
        let data = try JSONCoding.encoder.encode(PantryAdd(names: names))
        return try await run(request(endpoints.pantry(), method: "POST", authed: true, body: data), as: [PantryItem].self)
    }
    func pantryRemove(_ key: String) async throws {
        _ = try await perform(request(endpoints.pantryItem(key), method: "DELETE", authed: true))
    }
    func gear() async throws -> [Gear] { try await run(request(endpoints.gear()), as: [Gear].self) }
    func saveGear(id: UUID?, _ body: GearIn) async throws -> Gear {
        let data = try JSONCoding.encoder.encode(body)
        let req = try id.map { try request(endpoints.gearItem($0), method: "PUT", authed: true, body: data) }
            ?? request(endpoints.gear(), method: "POST", authed: true, body: data)
        return try await run(req, as: Gear.self)
    }
    func deleteGear(_ id: UUID) async throws {
        _ = try await perform(request(endpoints.gearItem(id), method: "DELETE", authed: true))
    }

    func whatCanIMake() async throws -> [PantryMatch] {
        try await run(request(endpoints.rankedByPantry()), as: [PantryMatch].self)
    }

    func libraryStatus() async throws -> LibraryStatus {
        try await run(request(endpoints.libraryBooks()), as: LibraryStatus.self)
    }

    func conversations() async throws -> [ConversationSummary] {
        try await run(request(endpoints.conversations()), as: [ConversationSummary].self)
    }

    func conversation(_ id: UUID) async throws -> ConversationFull {
        try await run(request(endpoints.conversation(id)), as: ConversationFull.self)
    }

    // MARK: - Ask (SSE)

    func ask(_ ask: AskRequest) -> AsyncThrowingStream<SSEEvent, Error> {
        do {
            let body = try JSONCoding.encoder.encode(ask)
            var req = try request(endpoints.ask(), method: "POST", body: body)
            req.setValue("text/event-stream", forHTTPHeaderField: "Accept")
            req.timeoutInterval = 120
            return SSEClient.stream(req, session: session)
        } catch {
            return AsyncThrowingStream { $0.finish(throwing: error) }
        }
    }

    // MARK: - Misc

    func health() async throws -> Bool {
        let req = try request(endpoints.healthz())
        let (_, http) = try await perform(req)
        return http.statusCode == 200
    }

    func qrURL(_ slug: String) -> URL? { endpoints.qr(slug) }
}
