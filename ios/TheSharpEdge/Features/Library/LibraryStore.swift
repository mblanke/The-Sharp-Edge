import SwiftUI

@MainActor
final class LibraryStore: ObservableObject {
    @Published var status: LibraryStatus?
    @Published var query = ""
    @Published var groups: [Grouping.BookGroup] = []
    @Published var isSearching = false
    @Published var searchError: String?
    @Published var didSearch = false
    /// True while the fast (unreranked) results are on screen and the full ones are loading.
    @Published var isRefining = false
    /// Restrict the search to one source file. Empty = the whole shelf.
    @Published var bookFilter = "" {
        didSet { if didSearch { pendingRefilter = true } }
    }
    /// Set when the scope changed after a search, so the view can re-run it.
    var pendingRefilter = false

    /// Books worth offering as a filter: files the index actually holds something for.
    /// Offering a book with no chunks would scope a question down to silence.
    var searchableBooks: [BookOut] {
        (status?.books ?? []).filter { $0.status == nil || $0.status == "indexed" }
    }

    func loadStatus(_ source: DataSource) async {
        status = try? await source.libraryStatus()
    }

    func search(_ source: DataSource) async {
        let q = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard q.count >= 2 else { return }
        isSearching = true
        searchError = nil
        didSearch = true
        groups = []
        let book = bookFilter.isEmpty ? nil : bookFilter
        // Two stages at once (docs/next-version.md, slice 3): the unreranked hits show as
        // soon as they land, and the reranked ones always replace them. A failed fast
        // stage is silent; the full stage reports any real failure.
        let fast = Task {
            guard let hits = try? await source.search(q, topK: 20, book: book, fast: true),
                  !hits.isEmpty, !Task.isCancelled, isSearching else { return }
            groups = Grouping.byBook(hits)
            isRefining = true
        }
        do {
            let hits = try await source.search(q, topK: 20, book: book, fast: false)
            fast.cancel()
            withAnimation(Motion.settle.animation) { groups = Grouping.byBook(hits) }
        } catch {
            fast.cancel()
            groups = []
            searchError = (error as? APIError)?.errorDescription ?? error.localizedDescription
        }
        isRefining = false
        isSearching = false
    }
}
