import SwiftUI

@MainActor
final class RecipeDetailStore: ObservableObject {
    @Published var recipe: RecipeFull?
    @Published var versions: [VersionSummary] = []
    @Published var target: Int = 1
    @Published var isLoading = false
    @Published var error: String?
    @Published var flashing = false
    /// Mirrors AppConfig.units; the view keeps it in sync so rows re-render on change.
    @Published var units: UnitSystem = .recipe
    /// Reading lens for a recipe kept in another language. The stored recipe is
    /// never altered — this only changes what the screen shows.
    @Published var english: RecipeTranslation?
    @Published var readEnglish = false
    @Published var translating = false

    /// The kitchen (slice 4). Best-effort: a recipe page never fails because the
    /// table or the batterie could not be read.
    @Published var diners: [Diner] = []
    @Published var gear: [Gear] = []
    /// The lists could not be read. Saying nothing then would read as "all clear" (CLAUDE.md §1).
    @Published var kitchenUnknown = false
    /// Show weights: rows the density table can't weigh keep their own measure.
    @Published var weights = false

    private(set) var slug: String = ""

    var base: Int { recipe?.baseYield ?? 1 }

    /// Can everyone on the list eat this as written? Guests too, as the web does: a celiac
    /// guest is the one person the check is for. nil when nobody has a constraint or the
    /// recipe is a reference card — "ok" must never mean "nobody asked".
    var verdict: Constraints.Result? {
        guard let recipe, recipe.category != "Reference",
              diners.contains(where: { !$0.constraints.isEmpty }) else { return nil }
        let v = recipe.currentVersion
        return Constraints.evaluate(gf: recipe.gf, ingredients: v.ingredients, steps: v.steps,
                                    diners: diners.map(\.asDomain))
    }

    /// Shared gear this recipe reaches for, shown only when a celiac is on the list.
    var sharedGear: [Equipment.Contamination] {
        guard let v = recipe?.currentVersion, diners.contains(where: { $0.constraints.contains("celiac") }) else { return [] }
        return Equipment.crossContamination((v.equipment ?? []).map(\.asDomain), inventory: gear.map(\.asDomain))
    }

    /// How far the recipe scales before it outgrows the largest vessel owned.
    var ceiling: Equipment.Ceiling? {
        guard let v = recipe?.currentVersion, !gear.isEmpty else { return nil }
        let c = Equipment.scaleCeiling(v.ingredients, inventory: gear.map(\.asDomain))
        return c.maxFactor == nil ? nil : c
    }

    /// 4× base, or less when the largest pot says so. Never below the base itself:
    /// the recipe as written is always reachable, even in a small kitchen.
    var maxYield: Int {
        let cap = max(base, base * 4)
        guard let f = ceiling?.maxFactor else { return cap }
        return min(cap, max(base, Int((Double(base) * f).rounded(.down))))
    }
    var factor: Double { base > 0 ? Double(target) / Double(base) : 1 }

    func load(_ source: DataSource, slug: String) async {
        self.slug = slug
        isLoading = true
        error = nil
        do {
            let full = try await source.recipe(slug)
            // `settle`: the screen fades up from its skeleton and rises into place.
            withAnimation(Motion.settle.animation) {
                recipe = full
                target = full.baseYield
            }
            // versions are best-effort; don't fail the screen if unavailable
            versions = (try? await source.versions(slug)) ?? []
            do {
                (diners, gear) = (try await source.diners(), try await source.gear())
                kitchenUnknown = false
            } catch {
                (diners, gear, kitchenUnknown) = ([], [], true)
            }
            // a translation may already be cached from an earlier read
            let cached = try? await source.translation(slug, lang: "en")
            english = (cached?.available == true) ? cached : nil
            readEnglish = false
        } catch {
            self.error = (error as? APIError)?.errorDescription ?? error.localizedDescription
        }
        isLoading = false
    }

    /// Words the screen should show, honouring the lens. Amounts never come from
    /// here — they stay the notebook's own.
    /// Keyed by the original name rather than a position: ingredients are grouped
    /// into sections for display, so row order is not the recipe's order.
    private var englishNames: [String: String] {
        guard let originals = recipe?.currentVersion.ingredients,
              let translated = english?.ingredients else { return [:] }
        return Dictionary(zip(originals.map(\.name), translated.map(\.name)),
                          uniquingKeysWith: { first, _ in first })
    }

    func displayName(_ original: String) -> String {
        guard readEnglish else { return original }
        return englishNames[original] ?? original
    }

    func displayStep(_ index: Int, fallback: String) -> String {
        guard readEnglish, let text = english?.steps?[safe: index]?.text else { return fallback }
        return text
    }

    var displayTitle: String {
        (readEnglish ? english?.title : nil) ?? recipe?.title ?? ""
    }

    var displayNotes: [String] {
        (readEnglish ? english?.notes : nil) ?? recipe?.currentVersion.notes ?? []
    }

    /// Translate once and keep it; the API caches per version so later reads are
    /// instant and a later edit invalidates it.
    func translate(_ source: DataSource) async {
        guard !translating else { return }
        translating = true
        defer { translating = false }
        do {
            let made = try await source.makeTranslation(slug, lang: "en")
            if made.available {
                english = made
                readEnglish = true
            }
        } catch {
            self.error = (error as? APIError)?.errorDescription ?? error.localizedDescription
        }
    }

    /// Scaled ingredient rows via the client mirror (instant; server /scale is canonical for export).
    var scaledRows: [ScaledRow] {
        guard let recipe else { return [] }
        let rows = ScalingEngine.scale(recipe.currentVersion.ingredients, baseYield: recipe.baseYield,
                                       targetYield: target, units: units)
        guard weights else { return rows }
        return rows.map { row in
            var row = row
            let i = row.ingredient
            // "0 g" (two bay leaves) reads as "none": keep the written measure instead.
            if i.amount != 0, let g = Density.gramsDisplay(i.amount * factor, unit: i.unit, name: i.name), g != "0 g" { row.display = g }
            return row
        }
    }

    /// Baker's percentages, only for a dough: nil when there is no flour or it can't be weighed.
    var formula: Density.Formula? {
        guard let v = recipe?.currentVersion else { return nil }
        return Density.bakersPercent(v.ingredients.map { var x = $0; x.amount *= factor; return x })
    }

    /// Swaps safe for everyone on the list (Substitutions.forConstraints), nil when the table has none.
    /// None at all when the table could not be read: an unfiltered list could offer a celiac
    /// the wheat flour it avoids, on the very page that says it couldn't check.
    func swaps(for name: String) -> Substitutions.Match? {
        if kitchenUnknown { return nil }
        return Substitutions.forConstraints(name, constraints: Array(Set(diners.flatMap(\.constraints))))
    }

    var sections: [Grouping.IngredientSection] { Grouping.sections(scaledRows) }

    /// Where a row sits in the whole ingredient list — the `ripple` flash is staggered
    /// down the page, and the sections are a view of the list, not its order.
    func rippleIndex(_ row: ScaledRow) -> Int {
        scaledRows.firstIndex { $0.id == row.id } ?? 0
    }

    func setTarget(_ v: Int) {
        target = min(maxYield, max(1, v))
        flash()
    }

    private var flashTask: Task<Void, Never>?
    func flash() {
        flashing = true
        flashTask?.cancel()
        flashTask = Task { [weak self] in
            try? await Task.sleep(nanoseconds: UInt64(Motion.ripple.durationMS * 1_000_000))
            await MainActor.run { self?.flashing = false }
        }
    }

    /// Build a claude.ai deep link embedding the scaled ingredient list (README §61 style).
    func askClaudeURL() -> URL? {
        guard let recipe else { return nil }
        let lines = scaledRows
            .filter { $0.ingredient.amount != 0 || !$0.display.isEmpty }
            .map { row -> String in
                let qty = row.display == ScalingEngine.emDash ? "" : row.display
                return "- \(qty) \(row.name)".trimmingCharacters(in: .whitespaces)
            }
            .joined(separator: "\n")
        let prompt = "I'm cooking \(recipe.title) for \(target) \(recipe.yieldWord). Ingredients:\n\(lines)\nHelp me tweak, substitute, or troubleshoot."
        var comps = URLComponents(string: "https://claude.ai/new")
        comps?.queryItems = [URLQueryItem(name: "q", value: prompt)]
        return comps?.url
    }
}
