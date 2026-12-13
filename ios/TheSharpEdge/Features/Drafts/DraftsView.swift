import PhotosUI
import SwiftUI

/// Drafts waiting for review, and the batch importers. A draft opens on its recipe page;
/// Edit there shows the hidden-gluten warnings and is where it goes live.
struct DraftsView: View {
    var onOpenRecipe: (String) -> Void
    @EnvironmentObject var env: AppEnvironment
    @EnvironmentObject var config: AppConfig
    @StateObject private var store = DraftsStore()
    @State private var links = ""
    @State private var picked: [PhotosPickerItem] = []

    var body: some View {
        List {
            if config.mode == .server {
                importSection
            } else {
                Section {
                    Text("Batch import needs a recipe server — it fetches pages and reads photos with the server's model. Drafts you save on this iPad still wait here.")
                        .font(Typography.body(14)).foregroundStyle(Theme.faint)
                }
                .paperRow()
            }

            if !store.flagged.isEmpty {
                Section {
                    ForEach(store.flagged) { c in
                        Button { onOpenRecipe(c.slug) } label: {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(c.title).font(Typography.body(15, weight: .semibold)).foregroundStyle(Theme.ink)
                                Text(c.gfRisks.map { "\($0.ingredient) (\($0.why))" }.joined(separator: " · "))
                                    .font(Typography.body(13)).foregroundStyle(Theme.accent)
                            }
                            .frame(maxWidth: .infinity, minHeight: Theme.minTouch, alignment: .leading)
                            .contentShape(Rectangle())
                        }
                    }
                } header: { SectionHeaderLabel(text: "Hidden gluten — check before tagging GF") }
                .paperRow()
            }

            if let failed = store.lastImport?.failed, !failed.isEmpty {
                Section {
                    ForEach(failed, id: \.item) { f in
                        Text("\(f.item) — \(f.error)").font(Typography.body(13)).foregroundStyle(Theme.faint)
                    }
                } header: { SectionHeaderLabel(text: "Didn't import") }
                .paperRow()
            }

            Section {
                if store.drafts.isEmpty && !store.isLoading {
                    Text("Nothing to review.").font(Typography.body(14)).foregroundStyle(Theme.faint)
                }
                ForEach(store.drafts) { d in
                    Button { onOpenRecipe(d.slug) } label: { draftRow(d) }
                }
            } header: { SectionHeaderLabel(text: "Waiting for review · \(store.drafts.count)") }
            .paperRow()
        }
        .paperList()
        .navigationTitle("Drafts")
        .overlay { if store.isLoading && store.drafts.isEmpty { ProgressView() } }
        .refreshable { await store.load(env.dataSource) }
        .task { await store.load(env.dataSource) }
        .onChange(of: picked) { _, items in
            guard !items.isEmpty else { return }
            Task {
                var jpegs: [Data] = []
                for item in items {
                    if let raw = try? await item.loadTransferable(type: Data.self),
                       let jpeg = downsampledJPEG(from: raw, maxPixel: 1400) { jpegs.append(jpeg) }
                }
                picked = []
                await store.importPhotos(env.dataSource, jpegs)
            }
        }
    }

    private var importSection: some View {
        Section {
            TextField("https://… one recipe page per line", text: $links, axis: .vertical)
                .lineLimit(2...6)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .font(Typography.body(15))
            HStack(spacing: 12) {
                Button {
                    Task { await store.importLinks(env.dataSource, links); if store.error == nil { links = "" } }
                } label: { Text("Import links") }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(links.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || store.importing)

                PhotosPicker(selection: $picked, maxSelectionCount: 50, matching: .images) {
                    Label("Import photos", systemImage: "camera")
                }
                .buttonStyle(SecondaryButtonStyle())
                .disabled(store.importing)
            }
            if store.importing {
                HStack(spacing: 8) {
                    ProgressView()
                    Text("Reading… a few seconds a link, about 15 s a photo")
                        .font(Typography.body(13)).foregroundStyle(Theme.faint)
                }
            }
            if let error = store.error {
                Text(error).font(Typography.body(13)).foregroundStyle(Theme.accent)
            }
        } header: { SectionHeaderLabel(text: "Import as drafts") }
        footer: {
            Text("Each one lands here as a draft. Nothing goes live until you open it and save it without the draft flag.")
                .font(Typography.body(12)).foregroundStyle(Theme.faint)
        }
        .paperRow()
    }

    private func draftRow(_ d: RecipeCard) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(d.title).font(Typography.display(18)).foregroundStyle(Theme.ink)
            Text([d.category, d.meta].compactMap { $0 }.joined(separator: " · "))
                .font(Typography.body(13)).foregroundStyle(Theme.faint)
            if let n = d.gfRisks, n > 0 {
                Text("\(n) hidden-gluten \(n == 1 ? "line" : "lines") — can't go live tagged GF until fixed")
                    .font(Typography.mono(12)).foregroundStyle(Theme.accent)
            }
        }
        .frame(maxWidth: .infinity, minHeight: Theme.minTouch, alignment: .leading)
        .contentShape(Rectangle())
    }
}
