import CoreSpotlight
import SwiftUI

enum SidebarRoute: Hashable {
    case recipe(String)   // slug
    case library
    case shopping
    case plan
    case ask(String?)     // optional recipe scope slug
    case glutenGuide
    case kitchen
    case drafts
    case settings
}

extension SidebarRoute {
    /// A string form for `SceneStorage`, so each window comes back showing what it
    /// showed. Also the vocabulary of the DEBUG `UITEST_ROUTE` hook.
    var storageKey: String {
        switch self {
        case let .recipe(slug): return "recipe:\(slug)"
        case .library: return "library"
        case .shopping: return "shopping"
        case .plan: return "plan"
        case let .ask(scope): return scope.map { "ask:\($0)" } ?? "ask"
        case .glutenGuide: return "gluten"
        case .kitchen: return "kitchen"
        case .drafts: return "drafts"
        case .settings: return "settings"
        }
    }

    init?(storageKey: String) {
        switch storageKey {
        case "": return nil
        case "library": self = .library
        case "shopping": self = .shopping
        case "plan": self = .plan
        case "ask": self = .ask(nil)
        case "gluten": self = .glutenGuide
        case "kitchen": self = .kitchen
        case "drafts": self = .drafts
        case "settings": self = .settings
        default:
            if storageKey.hasPrefix("recipe:") {
                self = .recipe(String(storageKey.dropFirst("recipe:".count)))
            } else if storageKey.hasPrefix("ask:") {
                self = .ask(String(storageKey.dropFirst("ask:".count)))
            } else {
                return nil
            }
        }
    }
}

struct RootView: View {
    /// The recipe a second window was opened on (`openWindow(value:)`); nil for the
    /// first window, which restores its own last route instead.
    var launchSlug: String? = nil

    @EnvironmentObject var env: AppEnvironment
    @EnvironmentObject var config: AppConfig
    @StateObject private var store = RecipeListStore()

    @State private var selection: SidebarRoute?
    @State private var columnVisibility: NavigationSplitViewVisibility = .all
    @State private var showImportPicker = false
    /// A `sharpedge://cook/...` link: open the recipe, then cook mode on that step.
    @State private var cookRequest: CookRequest?
    /// A cook picked up from another device — see `HandoffPayload`.
    @State private var handoff: HandoffPayload?
    @Environment(\.scenePhase) private var scenePhase
    @EnvironmentObject private var timers: TimerCenter
    /// Per-window: a restored or re-opened window shows what it showed, never a
    /// blank welcome beside the window that has the recipe.
    @SceneStorage("sharpedge.route") private var storedRoute = ""

    var body: some View {
        NavigationSplitView(columnVisibility: $columnVisibility) {
            SidebarView(store: store, selection: $selection,
                        showImportPicker: $showImportPicker)
                .navigationSplitViewColumnWidth(min: 300, ideal: 340, max: 420)
        } detail: {
            NavigationStack {
                VStack(spacing: 0) {
                    OfflineBanner()
                    TimerTrayView { timer in
                        apply(.cook(timer.slug, step: timer.step + 1))
                    }
                    detailView
                }
            }
            .environmentObject(store)
        }
        .navigationSplitViewStyle(.balanced)
        .background(keyboardShortcuts)
        // Scale all the way up to the largest accessibility size that still leaves a
        // two-column iPad usable; beyond it the step text is one word per line.
        .dynamicTypeSize(...DynamicTypeSize.accessibility3)
        // Gated on setup: loading behind the cover would fire a request at whatever URL
        // happens to be stored, which on a stranger's iPad is the owner's tailnet.
        .task(id: env.generation) {
            guard config.setupComplete else { return }
            await store.load(env.dataSource, gfOnly: config.gfOnly)
        }
        .tint(Theme.primary)
        .onAppear(perform: applyLaunchRoute)
        .onChange(of: selection) { _, route in storedRoute = route?.storageKey ?? "" }
        // "Open the goulash in The Sharp Edge": an intent with `openAppWhenRun`
        // foregrounds the app and hands it nothing, so it leaves the route behind
        // instead. Taken on the way to the front, and taking it consumes it.
        .onChange(of: scenePhase) { _, phase in
            guard phase == .active, let route = PendingRoute.take(from: IntentContext.defaults) else { return }
            apply(route)
        }
        // Widgets, the Live Activity and Shortcuts all arrive as sharpedge:// URLs —
        // and so does the web's "Open in app" link, which carries a hand-over.
        .onOpenURL { url in
            if let payload = HandoffPayload.parse(url: url) { receive(payload) }
            else if let route = Route.parse(url) { apply(route) }
        }
        // Spotlight has only the slug to give.
        .onContinueUserActivity(CSSearchableItemActionType) { activity in
            if let slug = SpotlightIndex.slug(from: activity) { selection = .recipe(slug) }
        }
        // Handoff from another device: the recipe, the scale, the step, the timers.
        .onContinueUserActivity(SpotlightIndex.activityType) { activity in
            if let payload = HandoffPayload.parse(activity: activity) { receive(payload) }
            else if let slug = SpotlightIndex.slug(from: activity) { selection = .recipe(slug) }
        }
        .fullScreenCover(isPresented: Binding(
            get: { !config.setupComplete },
            set: { _ in }          // no dismiss affordance: a choice has to be made
        )) {
            SetupView()
        }
        // Every arrival route for a .sharpedge file funnels through one confirmation
        // sheet — an import that happens on tap is how people lose recipes.
        .importingRecipes(showPicker: $showImportPicker)
    }

    /// Magic Keyboard: the standard ⌘, for Settings, ⌘⇧P for the plan, ⌘⇧L for the
    /// list. Hidden buttons so they work from any focus.
    private var keyboardShortcuts: some View {
        Group {
            Button("Settings") { selection = .settings }.keyboardShortcut(",", modifiers: .command)
            Button("Meal plan") { selection = .plan }.keyboardShortcut("p", modifiers: [.command, .shift])
            Button("Shopping list") { selection = .shopping }.keyboardShortcut("l", modifiers: [.command, .shift])
        }
        .opacity(0)
        .frame(width: 0, height: 0)
        .accessibilityHidden(true)
    }

    /// Where a window opens: the DEBUG screenshot hook, then the recipe a second
    /// window was asked for, then whatever this window showed last time.
    private func applyLaunchRoute() {
        // A cold launch from an intent: the scene is already active by the time the
        // first window renders, so there is no phase change to wait for. Whichever
        // window gets here first takes it — `take` is destructive.
        if let route = PendingRoute.take(from: IntentContext.defaults) {
            apply(route)
            return
        }
        guard selection == nil else { return }
        #if DEBUG
        // Screenshots/tests open a specific screen via an env var: a sidebar route
        // name, a bare slug, or a full sharpedge:// URL.
        if let route = ProcessInfo.processInfo.environment["UITEST_ROUTE"] {
            if let url = URL(string: route), let parsed = Route.parse(url) {
                apply(parsed)
            } else {
                selection = SidebarRoute(storageKey: route) ?? .recipe(route)
            }
            return
        }
        #endif
        if let launchSlug {
            selection = .recipe(launchSlug)
        } else if let restored = SidebarRoute(storageKey: storedRoute) {
            selection = restored
        }
    }

    /// A recipe arriving from another device. The timers are adopted here, where the
    /// store is, before the recipe screen is even built — a braise does not wait for
    /// a view to load. The scale and the step are handed to the recipe screen, which
    /// is the thing that knows how to show them.
    private func receive(_ payload: HandoffPayload) {
        timers.adopt(payload.timers)
        handoff = payload
        selection = .recipe(payload.slug)
    }

    private func apply(_ route: Route) {
        switch route {
        case let .recipe(slug):
            selection = .recipe(slug)
        case let .cook(slug, step):
            selection = .recipe(slug)
            cookRequest = CookRequest(slug: slug, stepIndex: step.map { $0 - 1 })
        case .plan:
            selection = .plan
        case .shopping, .pantry:
            selection = .shopping
        }
    }

    @ViewBuilder
    private var detailView: some View {
        switch selection {
        case let .recipe(slug):
            RecipeDetailView(slug: slug,
                             cookRequest: cookRequest?.slug == slug ? cookRequest : nil,
                             handoff: handoff?.slug == slug ? handoff : nil)
                .id(slug)
        case .library:
            LibraryView()
        case .shopping:
            ShoppingView()
        case .plan:
            PlanView(onOpenShopping: { selection = .shopping })
        case let .ask(scope):
            AskView(scopeSlug: scope)
                .id(scope ?? "all")
        case .glutenGuide:
            GlutenGuideView()
        case .kitchen:
            KitchenView(onOpenRecipe: { selection = .recipe($0) })
        case .drafts:
            DraftsView(onOpenRecipe: { selection = .recipe($0) })
        case .settings:
            SettingsView()
        case .none:
            NotebookHome(store: store, local: config.mode == .local) { selection = .recipe($0) }
        }
    }
}

/// What the detail pane shows before a recipe is picked: the notebook as a grid of
/// cards in glue-in order, instead of two lines of text beside a sidebar holding the same
/// recipes. Reads the sidebar's sections, so the GF toggle carries over.
private struct NotebookHome: View {
    @ObservedObject var store: RecipeListStore
    /// A device-hosted notebook has no printed cards to scan, so the standard line
    /// would be describing a thing this iPad cannot do.
    var local = false
    var onOpen: (String) -> Void

    private let columns = [GridItem(.adaptive(minimum: 240, maximum: 360), spacing: Theme.Space.m)]

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Theme.Space.xl) {
                VStack(alignment: .leading, spacing: 6) {
                    Text("The Sharp Edge")
                        .font(Typography.display(40))
                        .foregroundStyle(Theme.ink)
                    Text(local ? "Your recipes, on this iPad." : "Scan a card, scale the dish, cook.")
                        .font(Typography.body(17))
                        .foregroundStyle(Theme.faint)
                }
                // one grid in glue-in order, each card naming its category: a category
                // per row left most of a landscape iPad empty beside one-recipe sections
                LazyVGrid(columns: columns, alignment: .leading, spacing: Theme.Space.m) {
                    ForEach(store.sections) { section in
                        ForEach(section.recipes) { recipe in
                            Button { onOpen(recipe.slug) } label: { tile(recipe, category: section.name) }
                                .buttonStyle(.plain)
                                .hoverEffect(.lift)
                        }
                    }
                }
            }
            .padding(Theme.Space.xxl)
            .frame(maxWidth: 1180, alignment: .leading)
            .frame(maxWidth: .infinity)
        }
        .background(Theme.paper.ignoresSafeArea())
    }

    private func tile(_ recipe: RecipeCard, category: String) -> some View {
        CardSurface {
            VStack(alignment: .leading, spacing: 6) {
                Eyebrow(text: category)
                HStack(alignment: .firstTextBaseline) {
                    Text(recipe.title)
                        .font(Typography.display(20))
                        .foregroundStyle(Theme.ink)
                        .multilineTextAlignment(.leading)
                        .lineLimit(2)
                    Spacer(minLength: 6)
                    GFBadge(gf: recipe.gf)
                }
                if let meta = recipe.meta, !meta.isEmpty {
                    Text(meta)
                        .font(Typography.body(13))
                        .foregroundStyle(Theme.faint)
                        .lineLimit(2)
                        .multilineTextAlignment(.leading)
                }
            }
            .frame(maxWidth: .infinity, minHeight: 96, alignment: .topLeading)
        }
        .contentShape(RoundedRectangle(cornerRadius: Theme.Radius.lg, style: .continuous))
        .accessibilityElement(children: .combine)
    }
}
