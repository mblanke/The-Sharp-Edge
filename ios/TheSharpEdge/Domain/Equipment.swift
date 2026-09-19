import Foundation

/// The batterie: what the kitchen owns, and what that makes possible.
///
/// A literal port of `api/app/services/equipment.py`, pinned case-for-case by
/// `shared/fixtures/equipment.*.json` (CLAUDE.md §14): how far a recipe scales before
/// it outgrows the largest vessel, what it needs that the kitchen lacks, and which step
/// touches shared gear a celiac cook should not trust. The iPad clamps the scale
/// stepper with this in local notebook mode.
enum Equipment {

    static let kinds = ["pot", "pan", "oven", "burner", "appliance", "tool", "knife"]
    static let vesselKinds = ["pot", "pan", "appliance"]

    /// Gear that keeps crumbs and flour: shared use is a risk for a celiac diner.
    static let gfSharedTerms = [
        "toaster", "colander", "strainer", "sieve", "sifter", "cutting board", "chopping board",
        "board", "wooden spoon", "fryer", "deep fryer", "waffle iron", "pasta pot", "bread machine",
        "baking stone", "pizza stone", "rolling pin", "pastry brush",
        // The gf-reference card names shared grill grates and serving utensils;
        // neither was here, though `gf_audit` says to keep the two in step.
        "grill", "grate", "grater", "serving spoon", "serving utensil", "tongs",
    ]

    static let headroom = 0.8

    struct Item: Equatable {
        var kind: String
        var name: String
        var capacityMl: Double = 0
        var widthMm: Double = 0
        var depthMm: Double = 0
        var count: Int = 1
        var gfDedicated: Bool = false
        var notes: String? = nil
    }

    struct Need: Equatable {
        var kind: String
        var name: String? = nil
        var minCapacityMl: Double? = nil
        var stepIndex: Int? = nil
    }

    struct Volume: Equatable {
        var ml: Double
        var complete: Bool
    }

    struct Ceiling: Equatable {
        var maxFactor: Double?
        var limiting: String?
        var capacityMl: Double?
        var volumeMl: Double
        var complete: Bool
    }

    struct Contamination: Equatable {
        var stepIndex: Int?
        var kind: String
        var name: String
    }

    private static func round1(_ x: Double) -> Double { (x * 10 + 0.5).rounded(.down) / 10 }

    /// (millilitres, known). Weights with no density are taken as water and marked
    /// unknown; a countable with no piece weight is nil.
    static func ingredientVolumeMl(_ amount: Double, unit: String, name: String) -> (ml: Double?, known: Bool) {
        if amount == 0 { return (0, true) }
        if unit == "ml" { return (amount, true) }
        if let f = ScalingEngine.toMl[unit] { return (amount * f, true) }
        if unit == "g" || ScalingEngine.toG[unit] != nil {
            let grams = unit == "g" ? amount : amount * (ScalingEngine.toG[unit] ?? 0)
            guard let d = Density.densityFor(name) else { return (grams, false) }
            return (grams / d, true)
        }
        if unit.isEmpty {
            guard let w = Density.pieceWeight(name) else { return (nil, false) }
            return (amount * w / (Density.densityFor(name) ?? 1), true)
        }
        return (nil, false)
    }

    static func recipeVolumeMl(_ ingredients: [Ingredient]) -> Volume {
        var total = 0.0
        var complete = true
        for ing in ingredients {
            let (ml, known) = ingredientVolumeMl(ing.amount, unit: ing.unit, name: ing.name)
            if let ml { total += ml }
            if !known { complete = false }
        }
        return Volume(ml: round1(total), complete: complete)
    }

    static func scaleCeiling(_ ingredients: [Ingredient], inventory: [Item], headroom: Double = headroom) -> Ceiling {
        let vol = recipeVolumeMl(ingredients)
        let vessels = inventory.filter { vesselKinds.contains($0.kind) && $0.capacityMl > 0 && $0.count > 0 }
        guard let first = vessels.first, vol.ml > 0 else {
            return Ceiling(maxFactor: nil, limiting: nil, capacityMl: nil, volumeMl: vol.ml, complete: vol.complete)
        }
        var best = first
        for item in vessels.dropFirst() where item.capacityMl > best.capacityMl { best = item }
        let raw = best.capacityMl * headroom / vol.ml
        return Ceiling(maxFactor: (raw * 10 + 1e-9).rounded(.down) / 10, limiting: best.name,
                       capacityMl: best.capacityMl, volumeMl: vol.ml, complete: vol.complete)
    }

    private static func namesMatch(_ a: String, _ b: String) -> Bool {
        let ka = ShoppingMerge.normaliseName(a), kb = ShoppingMerge.normaliseName(b)
        if ka.isEmpty || kb.isEmpty { return false }
        return Density.hasTerm(ka, kb) || Density.hasTerm(kb, ka)
    }

    private static func satisfies(_ need: Need, _ item: Item) -> Bool {
        if item.kind != need.kind { return false }
        if item.count < 1 { return false }
        if let name = need.name, !name.isEmpty, !namesMatch(name, item.name) { return false }
        if let minimum = need.minCapacityMl, item.capacityMl < minimum { return false }
        return true
    }

    /// The needs nothing in the inventory satisfies, in recipe order.
    static func missingEquipment(_ needs: [Need], inventory: [Item]) -> [Need] {
        needs.filter { need in !inventory.contains { satisfies(need, $0) } }
    }

    /// The same terms as the key they will be compared against.
    ///
    /// The list is written the way a cook says them and compared against a *normalised*
    /// key, so a term that does not survive normalisation is dead. Exactly one did not:
    /// "tongs" singularises to "tong", so the one term naming the classic double-dip
    /// utensil never matched its own name. "grill tongs" warned, because "grill" is
    /// also on the list.
    static let gfSharedKeys: [String] = gfSharedTerms.map {
        let key = ShoppingMerge.normaliseName($0)
        return key.isEmpty ? $0 : key
    }

    private static func sharedRisk(_ name: String) -> Bool {
        let key = ShoppingMerge.normaliseName(name)
        return !key.isEmpty && gfSharedKeys.contains { Density.hasTerm(key, $0) }
    }

    /// Needs met only by shared gear that keeps gluten around, with their step.
    static func crossContamination(_ needs: [Need], inventory: [Item]) -> [Contamination] {
        var out: [Contamination] = []
        for need in needs {
            let matches = inventory.filter { satisfies(need, $0) }
            if matches.isEmpty || matches.contains(where: \.gfDedicated) { continue }
            let name = (need.name?.isEmpty == false ? need.name : nil) ?? matches.first?.name ?? ""
            if sharedRisk(name) || matches.contains(where: { sharedRisk($0.name) }) {
                out.append(Contamination(stepIndex: need.stepIndex, kind: need.kind, name: name))
            }
        }
        return out
    }
}
