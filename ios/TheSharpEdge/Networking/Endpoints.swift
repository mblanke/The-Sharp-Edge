import Foundation

/// Builds URLs for the /api/v1 surface.
struct Endpoints {
    let base: URL

    private func url(_ path: String, query: [String: String?] = [:]) -> URL? {
        guard var comps = URLComponents(url: base.appendingPathComponent("api/v1" + path),
                                        resolvingAgainstBaseURL: false) else { return nil }
        let items = query.compactMap { key, value -> URLQueryItem? in
            guard let value else { return nil }
            return URLQueryItem(name: key, value: value)
        }
        if !items.isEmpty { comps.queryItems = items }
        return comps.url
    }

    func recipes(category: String? = nil, q: String? = nil, gf: Bool? = nil, status: String? = nil) -> URL? {
        url("/recipes", query: [
            "category": category,
            "q": q,
            "gf": gf.map { $0 ? "true" : "false" },
            "status": status,
        ])
    }
    func recipe(_ slug: String) -> URL? { url("/recipes/\(slug)") }
    func versions(_ slug: String) -> URL? { url("/recipes/\(slug)/versions") }
    func version(_ slug: String, _ n: Int) -> URL? { url("/recipes/\(slug)/versions/\(n)") }
    func restoreVersion(_ slug: String, _ n: Int) -> URL? { url("/recipes/\(slug)/versions/\(n)/restore") }
    func scale(_ slug: String) -> URL? { url("/recipes/\(slug)/scale") }
    func qr(_ slug: String) -> URL? { url("/recipes/\(slug)/qr") }
    func createRecipe() -> URL? { url("/recipes") }
    func parsePhoto() -> URL? { url("/recipes/parse-photo") }
    func importBatch() -> URL? { url("/import/batch") }
    func importBatchPhotos() -> URL? { url("/import/batch/photos") }
    func translate() -> URL? { url("/recipes/translate") }
    func translation(_ slug: String, _ lang: String) -> URL? {
        url("/recipes/\(slug)/translations/\(lang)")
    }

    func parseIngredients() -> URL? { url("/parse/ingredients") }
    func parseSlug() -> URL? { url("/parse/slug") }
    func parseCategory() -> URL? { url("/parse/category") }

    func shopping() -> URL? { url("/shopping") }
    func shoppingText() -> URL? { url("/shopping/text") }
    func shoppingAdd() -> URL? { url("/shopping/add") }
    func shoppingDelete() -> URL? { url("/shopping/delete") }
    func shoppingItem(_ id: UUID) -> URL? { url("/shopping/\(id.uuidString.lowercased())") }
    func shoppingClear(checkedOnly: Bool) -> URL? {
        url("/shopping", query: ["checked_only": checkedOnly ? "true" : "false"])
    }

    func plan(week: String?) -> URL? { url("/plan", query: ["week": week]) }
    func planEntry(_ id: UUID) -> URL? { url("/plan/\(id.uuidString.lowercased())") }
    func planShopping(week: String) -> URL? { url("/plan/shopping-list", query: ["week": week]) }

    /// `fast`: the unreranked first stage of a two-stage search (docs/next-version.md, slice 3).
    func search(q: String, topK: Int, book: String? = nil, fast: Bool = false) -> URL? {
        var query = ["q": q, "top_k": String(topK)]
        if let book, !book.isEmpty { query["book"] = book }
        if fast { query["fast"] = "true" }
        return url("/search", query: query)
    }
    func diners() -> URL? { url("/diners") }
    func diner(_ id: UUID) -> URL? { url("/diners/\(id.uuidString.lowercased())") }
    func pantry() -> URL? { url("/pantry") }
    func pantryItem(_ key: String) -> URL? { url("/pantry/\(key.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) ?? key)") }
    func gear() -> URL? { url("/equipment") }
    func rankedByPantry() -> URL? { url("/recipes", query: ["rank": "pantry", "status": "active"]) }
    func gearItem(_ id: UUID) -> URL? { url("/equipment/\(id.uuidString.lowercased())") }
    func parsePassage() -> URL? { url("/recipes/parse-passage") }
    func parseText() -> URL? { url("/recipes/parse-text") }
    func libraryBooks() -> URL? { url("/library/books") }
    func conversations() -> URL? { url("/conversations") }
    func conversation(_ id: UUID) -> URL? { url("/conversations/\(id.uuidString.lowercased())") }
    func ask() -> URL? { url("/ask") }
    func healthz() -> URL? { url("/healthz") }
}
