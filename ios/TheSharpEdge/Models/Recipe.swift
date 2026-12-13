import Foundation

/// Mirrors api/app/schemas/recipe.py. Unknown keys are ignored on decode;
/// nil optionals are omitted on encode to match the server's exclude_none behaviour.

struct Ingredient: Codable, Hashable, Identifiable {
    var amount: Double        // 0 = to taste → em dash, never scales
    var unit: String
    var name: String
    var note: String?
    var section: String?

    // Stable identity for SwiftUI lists (index-independent within a version).
    var id: String { "\(section ?? "")|\(name)|\(unit)|\(amount)" }

    init(amount: Double = 0, unit: String = "", name: String, note: String? = nil, section: String? = nil) {
        self.amount = amount
        self.unit = unit
        self.name = name
        self.note = note
        self.section = section
    }

    enum CodingKeys: String, CodingKey { case amount, unit, name, note, section }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        amount = try c.decodeIfPresent(Double.self, forKey: .amount) ?? 0
        unit = try c.decodeIfPresent(String.self, forKey: .unit) ?? ""
        name = try c.decode(String.self, forKey: .name)
        note = try c.decodeIfPresent(String.self, forKey: .note)
        section = try c.decodeIfPresent(String.self, forKey: .section)
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(amount, forKey: .amount)
        try c.encode(unit, forKey: .unit)
        try c.encode(name, forKey: .name)
        try c.encodeIfPresent(note, forKey: .note)
        try c.encodeIfPresent(section, forKey: .section)
    }
}

struct Step: Codable, Hashable, Identifiable {
    var text: String
    var timerSeconds: Int?

    var id: String { text }

    init(text: String, timerSeconds: Int? = nil) {
        self.text = text
        self.timerSeconds = timerSeconds
    }

    enum CodingKeys: String, CodingKey {
        case text
        case timerSeconds = "timer_seconds"
    }
}

struct RecipeCard: Codable, Hashable, Identifiable {
    var slug: String
    var title: String
    var category: String
    var meta: String?
    var baseYield: Int
    var yieldWord: String
    var gf: Bool
    var noscale: Bool
    var status: String
    /// Hidden-gluten lines in a draft; only the review queue fills it.
    var gfRisks: Int? = nil

    var id: String { slug }

    enum CodingKeys: String, CodingKey {
        case slug, title, category, meta
        case baseYield = "base_yield"
        case yieldWord = "yield_word"
        case gf, noscale, status
        case gfRisks = "gf_risks"
    }
}

/// What a batch import landed: drafts, each with the audit's findings, and what failed.
struct BatchResult: Codable, Hashable {
    struct Created: Codable, Hashable, Identifiable {
        var slug: String
        var title: String
        var source: String?
        var gfRisks: [GFRisk]
        var id: String { slug }
        enum CodingKeys: String, CodingKey { case slug, title, source; case gfRisks = "gf_risks" }
    }
    struct GFRisk: Codable, Hashable { var ingredient: String; var term: String; var why: String }
    struct Failed: Codable, Hashable { var item: String; var error: String }
    var created: [Created]
    var failed: [Failed]
}

struct VersionOut: Codable, Hashable, Identifiable {
    var id: UUID
    var version: Int
    var label: String?
    var ingredients: [Ingredient]
    var steps: [Step]
    var notes: [String]
    var isCurrent: Bool
    var createdAt: Date
    /// What this version needs from the batterie. Optional: older payloads and local
    /// recipes written before slice 4 carry none.
    var equipment: [EquipmentNeed]?

    enum CodingKeys: String, CodingKey {
        case id, version, label, ingredients, steps, notes, equipment
        case isCurrent = "is_current"
        case createdAt = "created_at"
    }
}

/// One thing a recipe version needs (api/app/schemas/equipment.py `EquipmentNeed`).
struct EquipmentNeed: Codable, Hashable {
    var kind: String
    var name: String?
    var minCapacityMl: Double?
    /// 0-based into `steps`.
    var stepIndex: Int?

    enum CodingKeys: String, CodingKey {
        case kind, name
        case minCapacityMl = "min_capacity_ml"
        case stepIndex = "step_index"
    }

    var asDomain: Equipment.Need { Equipment.Need(kind: kind, name: name, minCapacityMl: minCapacityMl, stepIndex: stepIndex) }
}

struct VersionSummary: Codable, Hashable, Identifiable {
    var id: UUID
    var version: Int
    var label: String?
    var isCurrent: Bool
    var createdAt: Date

    enum CodingKeys: String, CodingKey {
        case id, version, label
        case isCurrent = "is_current"
        case createdAt = "created_at"
    }
}

struct RecipeFull: Codable, Hashable, Identifiable {
    var slug: String
    var title: String
    var category: String
    var meta: String?
    var baseYield: Int
    var yieldWord: String
    var gf: Bool
    var noscale: Bool
    var status: String
    var source: String?
    var currentVersion: VersionOut

    var id: String { slug }

    enum CodingKeys: String, CodingKey {
        case slug, title, category, meta
        case baseYield = "base_yield"
        case yieldWord = "yield_word"
        case gf, noscale, status, source
        case currentVersion = "current_version"
    }
}

/// POST body — creates a recipe and its version 1.
/// Differs from RecipeUpdate in exactly one way that matters: the slug is
/// caller-supplied and permanent. QR codes are printed against it (CLAUDE.md §5),
/// so it is generated once via /parse/slug and confirmed before save.
struct RecipeCreate: Codable, Identifiable {
    /// Presentation identity only — `sheet(item:)` needs it. Never sent on the wire.
    var id: String { slug.isEmpty ? "new" : slug }

    var slug: String
    var title: String
    var category: String
    var meta: String?
    var baseYield: Int
    var yieldWord: String
    var gf: Bool
    var noscale: Bool
    var source: String?
    /// Drafted from a copyrighted book in the library. Stays inside this deployment:
    /// the public-tier exports (master.md, cards.pdf) exclude it — CLAUDE.md §1.
    var isPrivate: Bool
    var status: String
    var label: String?
    var ingredients: [Ingredient]
    var steps: [Step]
    var notes: [String]

    init(slug: String = "", title: String = "", category: String = Category.order[0],
         meta: String? = nil, baseYield: Int = 4, yieldWord: String = "servings",
         gf: Bool = false, noscale: Bool = false, source: String? = nil,
         isPrivate: Bool = false,
         status: String = "draft", label: String? = nil,
         ingredients: [Ingredient] = [], steps: [Step] = [], notes: [String] = []) {
        self.slug = slug
        self.title = title
        self.category = category
        self.meta = meta
        self.baseYield = baseYield
        self.yieldWord = yieldWord
        self.gf = gf
        self.noscale = noscale
        self.source = source
        self.isPrivate = isPrivate
        self.status = status
        self.label = label
        self.ingredients = ingredients
        self.steps = steps
        self.notes = notes
    }

    enum CodingKeys: String, CodingKey {
        case slug, title, category, meta
        case baseYield = "base_yield"
        case yieldWord = "yield_word"
        case gf, noscale, source, status, label
        case isPrivate = "private"
        case ingredients, steps, notes
    }
}

/// PUT body — appends a new version. Slug never changes.
struct RecipeUpdate: Codable {
    var title: String?
    var category: String?
    var meta: String?
    var baseYield: Int?
    var yieldWord: String?
    var gf: Bool?
    var noscale: Bool?
    var source: String?
    var status: String?
    var label: String?
    var ingredients: [Ingredient]
    var steps: [Step]
    var notes: [String]

    enum CodingKeys: String, CodingKey {
        case title, category, meta
        case baseYield = "base_yield"
        case yieldWord = "yield_word"
        case gf, noscale, source, status, label
        case ingredients, steps, notes
    }
}
