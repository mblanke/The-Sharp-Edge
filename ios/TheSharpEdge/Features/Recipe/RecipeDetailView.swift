import SwiftUI

/// "Open cook mode on this recipe, at this step" — what a `sharpedge://cook/...` link
/// or a timer-tray tap asks for. A fresh `id` per request so the same step twice in a
/// row still opens.
struct CookRequest: Equatable {
    var slug: String
    /// 0-based; nil resumes the saved position.
    var stepIndex: Int?
    var id = UUID()
}

struct RecipeDetailView: View {
    let slug: String
    var cookRequest: CookRequest? = nil
    /// Arrived from another device: the scale to show, and the step to cook from.
    var handoff: HandoffPayload? = nil
    @EnvironmentObject var env: AppEnvironment
    @EnvironmentObject var config: AppConfig
    @EnvironmentObject var listStore: RecipeListStore
    @Environment(\.horizontalSizeClass) private var hSize
    @Environment(\.dynamicTypeSize) private var typeSize
    @StateObject private var store = RecipeDetailStore()

    /// Ingredients beside the method on an iPad; one column on a phone or at
    /// accessibility text sizes, where two columns would be two narrow ones.
    private var twoColumn: Bool { hSize == .regular && !typeSize.isAccessibilitySize }

    /// The Faïence tile stands in for a photograph. Recipes carry no cover yet, so
    /// it is always shown; the flag is where a cover will switch it off.
    var showTile = true

    @State private var showCook = false
    /// A recipe with no steps has no cook mode. An import or an edit can leave one,
    /// and every route in here — the button, a deep link, a hand-over — has to agree.
    private var canCook: Bool { store.recipe?.currentVersion.steps.isEmpty == false }
    @State private var cookStep: Int?
    @State private var showEdit = false
    @State private var showHistory = false
    @State private var addedToList = false
    @State private var addError: String?
    @StateObject private var shopping = ShoppingStore()
    @State private var checked: Set<String> = []
    var body: some View {
        Group {
            if store.isLoading && store.recipe == nil {
                RecipeSkeleton()
                    .transition(.opacity)
            } else if let error = store.error, store.recipe == nil {
                ErrorStateView(message: error) { Task { await store.load(env.dataSource, slug: slug) } }
            } else if let recipe = store.recipe {
                // `settle`: the store assigns the recipe inside withAnimation.
                content(recipe)
                    .transition(Motion.settleTransition)
            } else {
                Color.clear
            }
        }
        .background(Theme.paper.ignoresSafeArea())
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                // Available in both modes on purpose: sending somebody a recipe is the
                // point of the format, and the owner is the one with recipes to send.
                // Built from what is already loaded, so it costs nothing and needs no
                // second tap.
                if let recipe = store.recipe {
                    ShareLink(item: NotebookExport.current(recipe),
                              preview: SharePreview(recipe.title,
                                                    image: Image(systemName: "doc.text"))) {
                        Label("Share recipe", systemImage: "square.and.arrow.up")
                    }
                }
            }
        }
        .task(id: config.units) { store.units = config.units }
        // Handoff: the phone can pick this recipe up from the iPad at the scale it is
        // being read at. Cook mode publishes its own, with the step and the timers,
        // and this one stands down while that is on screen so the two do not fight.
        .userActivity(SpotlightIndex.activityType, isActive: store.recipe != nil && !showCook) { activity in
            guard let recipe = store.recipe else { return }
            let payload = HandoffPayload(slug: recipe.slug, yield: store.target)
            let source = SpotlightIndex.activity(
                payload, title: recipe.title,
                webURL: payload.webURL(base: HandoffWeb.base(apiBase: config.mode == .server ? config.baseURL : nil)))
            activity.title = source.title
            activity.userInfo = source.userInfo
            activity.requiredUserInfoKeys = source.requiredUserInfoKeys
            activity.isEligibleForHandoff = true
            activity.isEligibleForSearch = false
            activity.webpageURL = source.webpageURL
        }
        .task(id: env.generation) {
            await store.load(env.dataSource, slug: slug)
            if store.recipe != nil { apply(handoff) }
            if let cookRequest, canCook {
                cookStep = cookRequest.stepIndex
                showCook = true
            }
            #if DEBUG
            if ProcessInfo.processInfo.environment["UITEST_COOK"] == "1", canCook { showCook = true }
            if ProcessInfo.processInfo.environment["UITEST_HISTORY"] == "1" { showHistory = true }
            #endif
        }
        // Already on screen when the hand-over lands.
        .onChange(of: handoff) { _, payload in
            guard store.recipe != nil else { return }
            apply(payload)
        }
        // The recipe is already on screen and a link asks for cook mode on it.
        .onChange(of: cookRequest) { _, request in
            guard let request, canCook else { return }
            cookStep = request.stepIndex
            showCook = true
        }
        .fullScreenCover(isPresented: $showCook, onDismiss: { cookStep = nil }) {
            if let recipe = store.recipe {
                CookModeView(recipe: recipe, target: store.target, initialStep: cookStep)
            }
        }
        .alert("Added to the shopping list", isPresented: $addedToList) {
            Button("OK", role: .cancel) {}
        } message: {
            Text("Quantities were added to any lines already there, not replaced.")
        }
        .alert("Couldn't add to the list", isPresented: Binding(
            get: { addError != nil }, set: { if !$0 { addError = nil } })
        ) {
            Button("OK", role: .cancel) { addError = nil }
        } message: {
            Text(addError ?? "")
        }
        .sheet(isPresented: $showHistory) {
            VersionHistoryView(slug: slug, versions: store.versions) { restored in
                store.recipe = restored
                store.target = min(store.maxYield, max(1, store.target))
                Task { await store.load(env.dataSource, slug: slug) }
            }
        }
        .sheet(isPresented: $showEdit) {
            if let recipe = store.recipe {
                NavigationStack {
                    RecipeEditorView(recipe: recipe) { updated in
                        store.recipe = updated
                        // The sidebar keeps its own copy — refresh it, or a renamed
                        // recipe keeps showing its old title in the list.
                        Task { await listStore.load(env.dataSource, gfOnly: config.gfOnly) }
                        store.target = min(store.maxYield, max(1, store.target))
                    }
                }
            }
        }
    }

    @ViewBuilder
    private func content(_ recipe: RecipeFull) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Theme.Space.xl) {
                header(recipe)

                // No photographs yet, so every recipe wears its tile. When a cover
                // arrives this is what it replaces — same 3:2, same corner.
                if showTile { TileHero(slug: recipe.slug) }

                if !recipe.noscale {
                    CardSurface {
                        VStack(spacing: Theme.Space.m) {
                            ScaleStepper(
                                value: Binding(get: { store.target }, set: { store.setTarget($0) }),
                                unitWord: recipe.yieldWord,
                                minValue: 1, maxValue: store.maxYield, baseValue: recipe.baseYield,
                                onChange: {}
                            )
                            if store.target != recipe.baseYield {
                                Text("scaled from \(recipe.baseYield)")
                                    .font(Typography.mono(12)).foregroundStyle(Theme.faint)
                            }
                            if let c = store.ceiling, let pot = c.limiting, let f = c.maxFactor, f < 1 {
                                // Even the recipe as written overflows: the stepper still allows it, the note says so.
                                Text("too much for the \(pot) as written — use a bigger pot or two")
                                    .font(Typography.mono(12)).foregroundStyle(Theme.accent)
                            } else if let c = store.ceiling, let pot = c.limiting, store.maxYield < recipe.baseYield * 4 {
                                // The server calls the ceiling advisory (routers/recipes.py); the stepper clamps and says why.
                                Text("up to \(store.maxYield) — the \(pot) is the largest that fits")
                                    .font(Typography.mono(12)).foregroundStyle(Theme.faint)
                            }
                            Picker("Units", selection: Binding(
                                get: { config.units }, set: { config.units = $0 })) {
                                ForEach(UnitSystem.allCases) { Text($0.label).tag($0) }
                            }
                            .pickerStyle(.segmented)
                            .frame(maxWidth: 360)
                            .accessibilityLabel("Show amounts as written, metric, or imperial")
                            Toggle("Grams", isOn: $store.weights)
                                .font(Typography.mono(12))
                                .tint(Theme.primary)
                                .frame(maxWidth: 160)
                            if let f = store.formula {
                                Text("\(Self.number(f.hydration))% hydration · \(Self.number(f.flourG)) g flour")
                                    .font(Typography.mono(12)).foregroundStyle(Theme.faint)
                            }
                        }
                        .frame(maxWidth: .infinity)
                    }
                }

                if twoColumn {
                    HStack(alignment: .top, spacing: Theme.Space.xxl) {
                        ingredients
                            .frame(maxWidth: 400, alignment: .leading)
                        steps(recipe)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                } else {
                    ingredients
                    steps(recipe)
                }
                if !recipe.currentVersion.notes.isEmpty { notes(recipe) }
                if store.versions.count > 1 { VersionSwitcher(versions: store.versions) { showHistory = true } }
                actions(recipe)
            }
            .padding(Theme.Space.xl)
            .frame(maxWidth: twoColumn ? 1100 : 760, alignment: .leading)
            .frame(maxWidth: .infinity)
        }
    }

    private func header(_ recipe: RecipeFull) -> some View {
        VStack(alignment: .leading, spacing: Theme.Space.s) {
            Eyebrow(text: recipe.category)
            Text(store.displayTitle)
                .font(Typography.display(34))
                .foregroundStyle(Theme.ink)
                .fixedSize(horizontal: false, vertical: true)
            HStack(spacing: 10) {
                GFBadge(gf: recipe.gf)
                if let meta = recipe.meta, !meta.isEmpty {
                    Text(meta).font(Typography.body(15)).foregroundStyle(Theme.faint)
                }
            }
            languageLens
            if let source = recipe.source, !source.isEmpty {
                Text(source).font(Typography.body(13)).italic().foregroundStyle(Theme.faint)
            }
        }
    }

    /// Hidden-gluten flags on the read page, not only in the editor (CLAUDE.md §1).
    private var glutenRisks: [GlutenAudit.Risk] {
        guard let version = store.recipe?.currentVersion else { return [] }
        return GlutenAudit.scan(version.ingredients)
    }

    private var ingredients: some View {
        VStack(alignment: .leading, spacing: Theme.Space.m) {
            Text("Ingredients").font(Typography.display(22)).foregroundStyle(Theme.ink)
            GlutenRiskBanner(risks: glutenRisks)
            TableVerdictCard(verdict: store.verdict, sharedGear: store.sharedGear,
                             steps: store.recipe?.currentVersion.steps ?? [], unknown: store.kitchenUnknown)
            GlutenMethodBanner(risks: glutenScanned.methodRisks)
            GlutenCheckedNote(scanned: glutenScanned)
            GlutenLabelNote(names: glutenScanned.labelChecks)
            ForEach(store.sections) { section in
                if let name = section.name {
                    SectionHeaderLabel(text: name).padding(.top, 4)
                }
                ForEach(section.rows) { row in
                    ingredientRow(row)
                }
            }
        }
    }

    /// The same scan, reported as what ran rather than only what it found.
    private var glutenScanned: GlutenAudit.Scanned {
        GlutenAudit.scanned(store.recipe?.currentVersion.ingredients ?? [],
                            store.recipe?.currentVersion.steps ?? [])
    }

    private var riskyNames: Set<String> {
        Set(glutenRisks.map(\.ingredient))
    }

    private func ingredientRow(_ row: ScaledRow) -> some View {
        let isChecked = checked.contains(row.id)
        return HStack(alignment: .firstTextBaseline, spacing: 0) {
        Button {
            if isChecked { checked.remove(row.id) } else { checked.insert(row.id) }
        } label: {
            HStack(alignment: .firstTextBaseline, spacing: Theme.Space.m) {
                MonoQuantity(text: row.display, flashing: store.flashing,
                             index: store.rippleIndex(row))
                    .frame(minWidth: 74, alignment: .leading)
                HStack(alignment: .firstTextBaseline, spacing: 5) {
                    Text(store.displayName(row.name))
                        .font(Typography.body(16))
                        .foregroundStyle(Theme.ink)
                        .strikethrough(isChecked, color: Theme.faint)
                    if riskyNames.contains(row.name) {
                        GlutenRiskMarker()
                    }
                    // The note is read by the gluten audit — it can clear a risk or be
                    // the warning — and no surface showed it, so a cook could not see
                    // what the scan had seen.
                    if let note = row.note, !note.isEmpty {
                        Text("— \(note)")
                            .font(Typography.body(13))
                            .foregroundStyle(Theme.faint)
                    }
                }
                .opacity(isChecked ? 0.45 : 1)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .padding(.vertical, 6)
            .frame(minHeight: Theme.minTouch)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .hoverEffect(.highlight)
        swapMenu(row.name)
        }
    }

    @ViewBuilder private func swapMenu(_ name: String) -> some View {
        if let swap = store.swaps(for: name) {
            Menu {
                if swap.options.isEmpty {
                    Text("No swap here suits everyone at the table")
                }
                ForEach(swap.options, id: \.name) { o in
                    Text("\(o.name) — \(o.ratio)" + (o.note.isEmpty ? "" : " · \(o.note)"))
                }
            } label: {
                Text("swap").font(Typography.mono(11)).foregroundStyle(Theme.faint)
                    .frame(minWidth: Theme.minTouch, minHeight: Theme.minTouch)
            }
            .accessibilityLabel("Swaps for \(name)")
        }
    }

    private static func number(_ x: Double) -> String {
        x.rounded() == x ? String(Int(x)) : String(format: "%.1f", x)
    }

    /// Read a recipe kept in another language. Nothing here edits the recipe —
    /// the notebook keeps the cook's own words, this only changes what is shown.
    @ViewBuilder private var languageLens: some View {
        if store.english != nil {
            Button {
                store.readEnglish.toggle()
            } label: {
                Label(store.readEnglish ? "Showing English" : "Read in English",
                      systemImage: "character.book.closed")
                    .font(Typography.mono(12))
            }
            .buttonStyle(.bordered)
            .tint(store.readEnglish ? Theme.primaryDeep : Theme.faint)
        } else if store.translating {
            HStack(spacing: 8) {
                ProgressView()
                Text("Translating…").font(Typography.mono(12)).foregroundStyle(Theme.faint)
            }
        } else {
            Button {
                Task { await store.translate(env.dataSource) }
            } label: {
                Label("Read in English", systemImage: "character.book.closed")
                    .font(Typography.mono(12))
            }
            .buttonStyle(.bordered)
            .tint(Theme.accent)
        }
    }

    private func steps(_ recipe: RecipeFull) -> some View {
        VStack(alignment: .leading, spacing: Theme.Space.l) {
            Text("Method").font(Typography.display(22)).foregroundStyle(Theme.ink)
            ForEach(Array(recipe.currentVersion.steps.enumerated()), id: \.offset) { idx, step in
                HStack(alignment: .top, spacing: Theme.Space.m) {
                    Text("\(idx + 1)")
                        .font(Typography.mono(15, weight: .semibold))
                        .foregroundStyle(Theme.offWhite)
                        .frame(width: 28, height: 28)
                        .background(Theme.primary, in: Circle())
                    VStack(alignment: .leading, spacing: 6) {
                        Text(StepText.attributed(store.displayStep(idx, fallback: step.text)))
                            .font(Typography.body(17))
                            .foregroundStyle(Theme.ink)
                            .fixedSize(horizontal: false, vertical: true)
                        if let t = step.timerSeconds {
                            Label(timeString(t), systemImage: "timer")
                                .font(Typography.mono(12))
                                .foregroundStyle(Theme.accent)
                        }
                    }
                }
            }
        }
    }

    private func notes(_ recipe: RecipeFull) -> some View {
        VStack(alignment: .leading, spacing: Theme.Space.s) {
            Text("Notes").font(Typography.display(20)).foregroundStyle(Theme.ink)
            ForEach(Array(store.displayNotes.enumerated()), id: \.offset) { _, note in
                HStack(alignment: .top, spacing: 8) {
                    Text("•").foregroundStyle(Theme.faint)
                    Text(note).font(Typography.body(15)).foregroundStyle(Theme.faint)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
    }

    private func actions(_ recipe: RecipeFull) -> some View {
        VStack(spacing: Theme.Space.m) {
            Button { showCook = true } label: { Label("Cook mode", systemImage: "flame") }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(!canCook)

            HStack(spacing: Theme.Space.m) {
                NavigationLink {
                    AskView(scopeSlug: recipe.slug)
                } label: {
                    Label("Ask about this", systemImage: "bubble.left.and.text.bubble.right")
                }
                .buttonStyle(SecondaryButtonStyle())

                Button { showEdit = true } label: { Label("Edit", systemImage: "square.and.pencil") }
                    .buttonStyle(SecondaryButtonStyle())
            }

            // Adds the CURRENT scaled quantities, so what lands on the list matches
            // what you're actually cooking. A second recipe adds to existing lines.
            Button {
                Task {
                    if await shopping.add(env.dataSource, slug: recipe.slug, targetYield: store.target) {
                        addedToList = true
                    } else {
                        addError = shopping.error
                    }
                }
            } label: {
                Label("Add to shopping list (\(store.target) \(recipe.yieldWord))",
                      systemImage: "cart.badge.plus")
            }
            .buttonStyle(SecondaryButtonStyle())

            if let url = store.askClaudeURL() {
                Link(destination: url) {
                    Label("Ask Claude (claude.ai)", systemImage: "sparkles")
                }
                .buttonStyle(SecondaryButtonStyle())
            }
        }
        .padding(.top, Theme.Space.s)
    }

    /// Land a hand-over on the loaded recipe: the scale it was being read at, and
    /// cook mode on the step it was left on.
    private func apply(_ payload: HandoffPayload?) {
        guard let payload, payload.slug == slug else { return }
        store.setTarget(payload.yield)
        guard let step = payload.step, canCook else { return }
        cookStep = step - 1
        showCook = true
    }

    private func timeString(_ seconds: Int) -> String {
        let m = seconds / 60, s = seconds % 60
        if m > 0 && s > 0 { return "\(m) min \(s) s" }
        if m > 0 { return "\(m) min" }
        return "\(s) s"
    }
}

struct VersionSwitcher: View {
    var versions: [VersionSummary]
    /// Tapping opens the history, where a version can be read and restored. These
    /// used to be decoration — there was no endpoint behind them to switch to.
    var onOpen: () -> Void = {}

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.Space.s) {
            HStack {
                Text("Versions").font(Typography.display(20)).foregroundStyle(Theme.ink)
                Spacer()
                Button("History", action: onOpen).buttonStyle(GhostButtonStyle())
            }
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(versions) { v in
                        Button(action: onOpen) {
                            Chip(text: v.label ?? "v\(v.version)", selected: v.isCurrent)
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
        }
    }
}
