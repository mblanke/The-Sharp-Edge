import SwiftUI

struct SidebarView: View {
    @ObservedObject var store: RecipeListStore
    @EnvironmentObject var env: AppEnvironment
    @EnvironmentObject var config: AppConfig
    @Binding var selection: SidebarRoute?
    @Binding var showImportPicker: Bool
    @Environment(\.openWindow) private var openWindow
    @Environment(\.supportsMultipleWindows) private var supportsMultipleWindows

    @State private var showCapture = false
    @State private var showPhotoCapture = false
    @State private var showPasteCapture = false
    @State private var draft: RecipeCreate?
    @State private var query = ""
    @State private var searchPresented = false

    /// The sections, narrowed by the search field: title, category or meta line.
    private var visibleSections: [Grouping.CategorySection] {
        let q = query.trimmingCharacters(in: .whitespaces).lowercased()
        guard !q.isEmpty else { return store.sections }
        return store.sections.compactMap { section in
            let hits = section.recipes.filter {
                $0.title.lowercased().contains(q)
                    || section.name.lowercased().contains(q)
                    || ($0.meta ?? "").lowercased().contains(q)
            }
            return hits.isEmpty ? nil : Grouping.CategorySection(name: section.name, recipes: hits)
        }
    }

    var body: some View {
        List(selection: $selection) {
            Section {
                Toggle(isOn: Binding(
                    get: { config.gfOnly },
                    set: { config.gfOnly = $0; store.applyFilter(gfOnly: $0) }
                )) {
                    Label("Gluten-free only", systemImage: "leaf")
                        .font(Typography.body(15, weight: .semibold))
                }
                .tint(Theme.primary)
            }

            if store.isLoading && store.sections.isEmpty {
                Section {
                    ForEach(0..<6, id: \.self) { _ in SkeletonRow() }
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("Loading recipes")
            } else if let error = store.error, store.sections.isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    Text(error).font(Typography.body(14)).foregroundStyle(Theme.faint)
                    Button("Retry") { Task { await store.load(env.dataSource, gfOnly: config.gfOnly) } }
                        .buttonStyle(GhostButtonStyle())
                }
            } else if store.sections.isEmpty {
                // A device-hosted notebook starts empty, and an empty sidebar with no
                // explanation is exactly the poor greeting the setup screen exists to
                // avoid. Say where recipes come from rather than showing nothing.
                ContentUnavailableView {
                    Label(config.mode == .local ? "No recipes yet" : "No recipes here yet",
                          systemImage: "book.closed")
                } description: {
                    Text(config.mode == .local
                         ? "This iPad keeps its own notebook. Add your first recipe with ＋ above — type it in, or dictate it in English, French, German or Romanian."
                         : "The server has no active recipes to show.")
                } actions: {
                    if config.mode == .local {
                        Button { draft = RecipeCreate() } label: {
                            Label("Add a recipe", systemImage: "square.and.pencil")
                        }
                        .buttonStyle(SecondaryButtonStyle())
                    }
                }
            } else if visibleSections.isEmpty {
                ContentUnavailableView.search(text: query)
            }

            ForEach(visibleSections) { section in
                Section {
                    ForEach(section.recipes) { recipe in
                        recipeRow(recipe)
                            .tag(SidebarRoute.recipe(recipe.slug))
                            .contextMenu {
                                // Stage Manager / Split View: this recipe beside the
                                // one already open. iPhone has no second window.
                                if supportsMultipleWindows {
                                    Button {
                                        openWindow(value: recipe.slug)
                                    } label: {
                                        Label("Open in New Window", systemImage: "rectangle.split.2x1")
                                    }
                                }
                            }
                    }
                } header: {
                    Text(section.name).font(Typography.mono(12, weight: .semibold)).foregroundStyle(Theme.accent)
                }
            }

            Section {
                navRow("Meal plan", systemImage: "calendar", route: .plan)
                navRow("Shopping list", systemImage: "cart", route: .shopping)
                navRow("Kitchen", systemImage: "refrigerator", route: .kitchen)
                navRow("Drafts", systemImage: "tray", route: .drafts)
                // Absent rather than disabled on a device-hosted notebook. These read
                // the owner's private cookbook corpus, which is not part of what gets
                // shared (CLAUDE.md §1) — and a greyed-out row advertises it.
                if config.hasLibrary {
                    navRow("Library", systemImage: "books.vertical", route: .library)
                    navRow("Ask", systemImage: "bubble.left.and.text.bubble.right", route: .ask(nil))
                }
                navRow("Hidden-gluten guide", systemImage: "exclamationmark.shield", route: .glutenGuide)
                navRow("Settings", systemImage: "gearshape", route: .settings)
            } header: {
                Text("Tools").font(Typography.mono(12, weight: .semibold)).foregroundStyle(Theme.accent)
            }
        }
        .listStyle(.sidebar)
        .paperList()
        .animation(.default, value: visibleSections.map(\.id))
        .searchable(text: $query, isPresented: $searchPresented, placement: .sidebar, prompt: "Find a recipe")
        .background(keyboardShortcuts)
        .navigationTitle("The Sharp Edge")
        .refreshable { await store.load(env.dataSource, gfOnly: config.gfOnly) }
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Menu {
                    Button { draft = RecipeCreate() } label: {
                        Label("Type it in", systemImage: "square.and.pencil")
                    }
                    Button { showCapture = true } label: {
                        Label("Dictate it", systemImage: "mic")
                    }
                    // Vision runs on the server's GB10s — a device-hosted
                    // notebook has no model to read the page with.
                    if config.mode == .server {
                        Button { showPhotoCapture = true } label: {
                            Label("Photograph a page", systemImage: "camera")
                        }
                    }
                    // Pasted text is structured on the device; no server needed.
                    Button { showPasteCapture = true } label: {
                        Label("Paste recipe text", systemImage: "doc.on.clipboard")
                    }
                    Divider()
                    Button { showImportPicker = true } label: {
                        Label("Import from a file", systemImage: "square.and.arrow.down")
                    }
                } label: {
                    Label("Add recipe", systemImage: "plus")
                }
            }
        }
        .onAppear {
            #if DEBUG
            // Screenshot hook, same idea as RootView's UITEST_ROUTE.
            switch ProcessInfo.processInfo.environment["UITEST_SHEET"] {
            case "capture": showCapture = true
            case "photo": showPhotoCapture = true
            case "paste": showPasteCapture = true
            case "create": draft = RecipeCreate()
            case "create-filled":
                draft = RecipeCreate(
                    slug: "screenshot-probe", title: "Screenshot Probe", category: "Pasta",
                    ingredients: [Ingredient(amount: 2, unit: "tbsp", name: "olive oil"),
                                  Ingredient(amount: 500, unit: "g", name: "San Marzano tomatoes"),
                                  Ingredient(amount: 0, unit: "", name: "salt")],
                    steps: [Step(text: "Sweat the aromatics."), Step(text: "Simmer 40 minutes.")],
                    notes: ["Better the next day."])
            default: break
            }
            #endif
        }
        .sheet(isPresented: $showPhotoCapture) {
            PhotoCaptureView { captured in
                showPhotoCapture = false
                // Same rule as dictation: the draft lands on the editable form.
                draft = captured
            }
        }
        .sheet(isPresented: $showPasteCapture) {
            PasteCaptureView { captured in
                showPasteCapture = false
                // Same rule again: pasted text lands on the editable form.
                draft = captured
            }
        }
        .sheet(isPresented: $showCapture) {
            VoiceCaptureView { captured in
                showCapture = false
                // Dictation is never 100% right, so it always lands on the editable
                // form rather than saving straight through.
                draft = captured
            }
        }
        .sheet(item: $draft) { newDraft in
            NavigationStack {
                RecipeEditorView(mode: .create(newDraft)) { saved in
                    Task { await store.load(env.dataSource, gfOnly: config.gfOnly) }
                    selection = .recipe(saved.slug)
                }
            }
        }
    }

    /// Magic Keyboard: ⌘N types a new recipe, ⌘F finds one. Hidden buttons, the
    /// same device cook mode uses, so the shortcuts work from any focus.
    private var keyboardShortcuts: some View {
        Group {
            Button("New recipe") { draft = RecipeCreate() }.keyboardShortcut("n", modifiers: .command)
            Button("Find") { searchPresented = true }.keyboardShortcut("f", modifiers: .command)
        }
        .opacity(0)
        .frame(width: 0, height: 0)
        .accessibilityHidden(true)
    }

    private func recipeRow(_ recipe: RecipeCard) -> some View {
        HStack(spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text(recipe.title)
                    .font(Typography.body(16, weight: .semibold))
                    .foregroundStyle(Theme.ink)
                if let meta = recipe.meta, !meta.isEmpty {
                    Text(meta)
                        .font(Typography.body(12))
                        .foregroundStyle(Theme.faint)
                        .lineLimit(1)
                }
            }
            Spacer(minLength: 6)
            GFBadge(gf: recipe.gf)
        }
        .padding(.vertical, 4)
        .frame(minHeight: Theme.minTouch)
    }

    private func navRow(_ title: String, systemImage: String, route: SidebarRoute) -> some View {
        Label(title, systemImage: systemImage)
            .font(Typography.body(15, weight: .medium))
            .frame(minHeight: Theme.minTouch)
            .tag(route)
    }
}
