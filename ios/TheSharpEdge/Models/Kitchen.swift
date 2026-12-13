import Foundation

// Who the kitchen cooks for, what is in the house, and the gear it owns
// (docs/next-version.md, slice 4). Wire shapes match api/app/schemas/{diner,pantry,equipment}.py.
//
// `removedAt` is local only: a local notebook marks a deletion rather than erasing the
// row, so two devices can one day merge their lists (roadmap-v2: a physical delete is
// unmergeable). The server never sends it, and lists never show a removed row.

struct Diner: Codable, Identifiable, Hashable {
    var id: UUID
    var name: String
    /// `Constraints.all` names, e.g. "celiac".
    var constraints: [String]
    /// False for a guest — someone who is not always at the table.
    var household: Bool
    var removedAt: Date?

    enum CodingKeys: String, CodingKey {
        case id, name, constraints, household
        case removedAt = "removed_at"
    }

    var asDomain: Constraints.Diner { Constraints.Diner(name: name, constraints: constraints) }
}

struct DinerIn: Codable, Hashable {
    var name: String
    var constraints: [String] = []
    var household = true
}

struct PantryItem: Codable, Identifiable, Hashable {
    /// The merge key (`Pantry.key`), so "Eggs" and "egg" are one item.
    var key: String
    var name: String
    var addedAt: Date
    var removedAt: Date?
    var id: String { key }

    enum CodingKeys: String, CodingKey {
        case key, name
        case addedAt = "added_at"
        case removedAt = "removed_at"
    }
}

struct PantryAdd: Codable { var names: [String] }

/// One row of "what can I make": a recipe and what the pantry lacks for it.
struct PantryMatch: Codable, Identifiable, Hashable {
    var slug: String
    var title: String
    var missing: Int
    var missingNames: [String]
    var id: String { slug }

    enum CodingKeys: String, CodingKey {
        case slug, title, missing
        case missingNames = "missing_names"
    }

    /// The device-side ranking (Pantry.rank, fixture-pinned to the server).
    static func rank(_ recipes: [(card: RecipeCard, ingredients: [Ingredient])], pantry: [PantryItem]) -> [PantryMatch] {
        let titles = Dictionary(recipes.map { ($0.card.slug, $0.card.title) }, uniquingKeysWith: { a, _ in a })
        let candidates = recipes.map {
            Pantry.Candidate(slug: $0.card.slug, title: $0.card.title, noscale: $0.card.noscale, ingredients: $0.ingredients)
        }
        return Pantry.rank(candidates, pantry: pantry.map(\.name)).map {
            PantryMatch(slug: $0.slug, title: titles[$0.slug] ?? $0.slug, missing: $0.missing, missingNames: $0.missingNames)
        }
    }
}

struct Gear: Codable, Identifiable, Hashable {
    var id: UUID
    var kind: String
    var name: String
    var capacityMl: Double?
    var widthMm: Double?
    var depthMm: Double?
    /// 0 for something owned but out of action.
    var count: Int
    /// Kept for gluten-free cooking only; a celiac diner can trust it.
    var gfDedicated: Bool
    var notes: String?
    var removedAt: Date?

    enum CodingKeys: String, CodingKey {
        case id, kind, name, count, notes
        case capacityMl = "capacity_ml"
        case widthMm = "width_mm"
        case depthMm = "depth_mm"
        case gfDedicated = "gf_dedicated"
        case removedAt = "removed_at"
    }

    var asDomain: Equipment.Item {
        Equipment.Item(kind: kind, name: name, capacityMl: capacityMl ?? 0, widthMm: widthMm ?? 0,
                       depthMm: depthMm ?? 0, count: count, gfDedicated: gfDedicated, notes: notes)
    }
}

struct GearIn: Codable, Hashable {
    var kind: String
    var name: String
    var capacityMl: Double?
    var widthMm: Double?
    var depthMm: Double?
    var count = 1
    var gfDedicated = false
    var notes: String?

    enum CodingKeys: String, CodingKey {
        case kind, name, count, notes
        case capacityMl = "capacity_ml"
        case widthMm = "width_mm"
        case depthMm = "depth_mm"
        case gfDedicated = "gf_dedicated"
    }
}

/// The device-side rules for the three lists, shared by local notebook mode and the
/// sample data so both behave like the server: same order, same merge of pantry names,
/// and deletions that mark rather than erase.
enum KitchenRows {
    static func liveDiners(_ rows: [Diner]) -> [Diner] {
        rows.filter { $0.removedAt == nil }.sorted {
            $0.household != $1.household ? $0.household : $0.name.lowercased() < $1.name.lowercased()
        }
    }

    static func livePantry(_ rows: [PantryItem]) -> [PantryItem] {
        rows.filter { $0.removedAt == nil }.sorted { $0.name.lowercased() < $1.name.lowercased() }
    }

    static func liveGear(_ rows: [Gear]) -> [Gear] {
        rows.filter { $0.removedAt == nil }.sorted {
            $0.kind != $1.kind ? $0.kind < $1.kind : $0.name.lowercased() < $1.name.lowercased()
        }
    }

    static func saveDiner(_ rows: inout [Diner], id: UUID?, _ body: DinerIn) throws -> Diner {
        let name = body.name.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !name.isEmpty else { throw APIError.server(status: 422, detail: "A diner needs a name.") }
        let constraints = body.constraints.filter(Constraints.all.contains)
        if let id, let i = rows.firstIndex(where: { $0.id == id && $0.removedAt == nil }) {
            rows[i].name = name; rows[i].constraints = constraints; rows[i].household = body.household
            return rows[i]
        }
        if id != nil { throw APIError.notFound }
        let row = Diner(id: UUID(), name: name, constraints: constraints, household: body.household)
        rows.append(row)
        return row
    }

    static func saveGear(_ rows: inout [Gear], id: UUID?, _ body: GearIn) throws -> Gear {
        let name = body.name.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !name.isEmpty, Equipment.kinds.contains(body.kind) else {
            throw APIError.server(status: 422, detail: "Gear needs a name and a known kind.")
        }
        var row = Gear(id: id ?? UUID(), kind: body.kind, name: name, capacityMl: body.capacityMl,
                       widthMm: body.widthMm, depthMm: body.depthMm, count: max(0, body.count),
                       gfDedicated: body.gfDedicated, notes: body.notes)
        if let id {
            guard let i = rows.firstIndex(where: { $0.id == id && $0.removedAt == nil }) else { throw APIError.notFound }
            row.id = id
            rows[i] = row
        } else {
            rows.append(row)
        }
        return row
    }

    /// Upsert by merge key, like `pantry._add_names`: a name already in the house is not
    /// added twice, and one that was removed comes back.
    static func addPantry(_ rows: inout [PantryItem], names: [String], now: Date = Date()) {
        for raw in names {
            let name = raw.trimmingCharacters(in: .whitespacesAndNewlines)
            let key = Pantry.key(name)
            guard !key.isEmpty else { continue }
            if let i = rows.firstIndex(where: { $0.key == key }) {
                if rows[i].removedAt != nil { rows[i].removedAt = nil; rows[i].name = name; rows[i].addedAt = now }
            } else {
                rows.append(PantryItem(key: key, name: name, addedAt: now))
            }
        }
    }

    static func remove<T>(_ rows: inout [T], where match: (T) -> Bool, mark: (inout T) -> Void) throws {
        guard let i = rows.firstIndex(where: match) else { throw APIError.notFound }
        mark(&rows[i])
    }
}
