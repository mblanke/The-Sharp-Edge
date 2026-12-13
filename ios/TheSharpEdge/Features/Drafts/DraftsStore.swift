import Foundation

/// The review queue (docs/next-version.md, slice 5): drafts waiting to be read, and the batch
/// importers that fill it. Nothing here saves a recipe live — a draft goes live only from
/// the editor, and the server refuses a GF-tagged one the audit still flags.
@MainActor
final class DraftsStore: ObservableObject {
    @Published var drafts: [RecipeCard] = []
    @Published var lastImport: BatchResult?
    @Published var isLoading = false
    @Published var importing = false
    @Published var error: String?

    /// Drafts from the last import that the audit flagged, for the warning card.
    var flagged: [BatchResult.Created] { (lastImport?.created ?? []).filter { !$0.gfRisks.isEmpty } }

    func load(_ source: DataSource) async {
        isLoading = true
        error = nil
        do { drafts = try await source.drafts() } catch { self.error = error.localizedDescription }
        isLoading = false
    }

    /// One link per whitespace-separated token; anything not http(s) is dropped, as on the web.
    func importLinks(_ source: DataSource, _ text: String) async {
        let urls = text.split(whereSeparator: \.isWhitespace).map(String.init)
            .filter { $0.lowercased().hasPrefix("http://") || $0.lowercased().hasPrefix("https://") }
        guard !urls.isEmpty else { error = "Paste one or more http(s) links."; return }
        await run(source) { try await source.importLinks(Array(urls.prefix(50))) }
    }

    func importPhotos(_ source: DataSource, _ jpegs: [Data]) async {
        guard !jpegs.isEmpty else { error = "Choose one or more photos."; return }
        await run(source) { try await source.importPhotos(Array(jpegs.prefix(50))) }
    }

    private func run(_ source: DataSource, _ call: () async throws -> BatchResult) async {
        importing = true
        error = nil
        do {
            lastImport = try await call()
            drafts = try await source.drafts()
        } catch {
            self.error = error.localizedDescription
        }
        importing = false
    }
}
