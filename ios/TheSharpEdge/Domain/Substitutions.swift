import Foundation

/// The substitution engine: what to use instead, and for whom.
///
/// A literal port of `api/app/services/substitutions.py`, pinned case-for-case by
/// `shared/fixtures/substitutions.*.json` (CLAUDE.md §14). Every option carries the
/// constraints it would break, so `forConstraints` hands a celiac or vegan diner only
/// the swaps that are safe for them. The iPad answers "what can I use instead" in local
/// notebook mode, so this file is the table.
enum Substitutions {

    struct Option: Equatable {
        var name: String
        var ratio: String
        var note: String = ""
        var avoid: [String] = []
    }

    struct Match: Equatable {
        var term: String
        var options: [Option]
    }

    private static func o(_ name: String, _ ratio: String, _ note: String = "", _ avoid: [String] = []) -> Option {
        Option(name: name, ratio: ratio, note: note, avoid: avoid)
    }

    /// (term, options). Terms are in normalised form; order is specific-first.
    static let table: [(String, [Option])] = [
        ("brown sugar", [
            o("white sugar + molasses", "1 cup + 1 tbsp", "per cup of brown sugar"),
            o("coconut sugar", "1:1", "less moist"),
        ]),
        ("icing sugar", [o("granulated sugar, blitzed", "1:1", "with 1 tsp cornstarch per cup")]),
        ("sugar", [
            o("maple syrup", "¾ cup per cup", "reduce other liquid by 3 tbsp"),
            o("honey", "¾ cup per cup", "reduce other liquid; browns faster", ["vegan"]),
            o("coconut sugar", "1:1"),
        ]),
        ("buttermilk", [
            o("milk + lemon juice", "1 cup + 1 tbsp", "rest 5 minutes", ["vegan", "dairy_free"]),
            o("plain yogurt, thinned", "1:1", "thin with milk", ["vegan", "dairy_free"]),
            o("kefir", "1:1", "", ["vegan", "dairy_free"]),
            o("oat milk + lemon juice", "1 cup + 1 tbsp", "rest 5 minutes"),
        ]),
        ("heavy cream", [
            o("evaporated milk", "1:1", "will not whip", ["vegan", "dairy_free"]),
            o("milk + butter", "¾ cup + ¼ cup", "per cup; will not whip", ["vegan", "dairy_free"]),
            o("coconut cream", "1:1", "coconut flavour; whips when chilled"),
            o("cashew cream", "1:1", "soak and blend", ["nut_free"]),
        ]),
        ("sour cream", [
            o("Greek yogurt", "1:1", "", ["vegan", "dairy_free"]),
            o("crème fraîche", "1:1", "", ["vegan", "dairy_free"]),
            o("coconut yogurt", "1:1", "tangier"),
        ]),
        ("cream cheese", [
            o("mascarpone", "1:1", "sweeter, softer", ["vegan", "dairy_free"]),
            o("strained Greek yogurt", "1:1", "for spreads and dips", ["vegan", "dairy_free"]),
            o("blended silken tofu", "1:1", "with a squeeze of lemon"),
        ]),
        ("cream", [
            o("evaporated milk", "1:1", "", ["vegan", "dairy_free"]),
            o("coconut cream", "1:1", "coconut flavour"),
            o("cashew cream", "1:1", "", ["nut_free"]),
        ]),
        ("peanut butter", [
            o("almond butter", "1:1", "", ["nut_free"]),
            o("sunflower seed butter", "1:1", "nut-free"),
            o("tahini", "1:1", "more bitter"),
        ]),
        ("butter", [
            o("ghee", "1:1", "for cooking; not for creaming", ["vegan", "dairy_free"]),
            o("olive oil", "¾ cup per cup", "for cooking and quick breads"),
            o("coconut oil", "1:1", "solid when cold; use refined for no flavour"),
            o("plant-based butter", "1:1"),
        ]),
        ("parmesan", [
            o("pecorino romano", "1:1", "saltier", ["vegan", "dairy_free"]),
            o("grana padano", "1:1", "", ["vegan", "dairy_free"]),
            o("nutritional yeast", "½ the amount", "for a cheesy note"),
        ]),
        ("ricotta", [
            o("cottage cheese, blended", "1:1", "", ["vegan", "dairy_free"]),
            o("tofu ricotta", "1:1", "crumbled firm tofu, lemon, salt"),
        ]),
        ("yogurt", [
            o("sour cream", "1:1", "", ["vegan", "dairy_free"]),
            o("coconut yogurt", "1:1"),
            o("soy yogurt", "1:1"),
        ]),
        ("milk", [
            o("oat milk", "1:1", "creamiest plant milk"),
            o("soy milk", "1:1", "best for baking"),
            o("almond milk", "1:1", "thinner", ["nut_free"]),
        ]),
        ("egg", [
            o("flax egg", "1 tbsp ground flax + 3 tbsp water", "per egg; binding only, rest 5 minutes"),
            o("chia egg", "1 tbsp chia + 3 tbsp water", "per egg; binding only"),
            o("applesauce", "¼ cup per egg", "baking; adds moisture"),
            o("aquafaba", "3 tbsp per egg", "whips like whites"),
        ]),
        ("mayonnaise", [
            o("Greek yogurt", "1:1", "tangier", ["vegan", "dairy_free"]),
            o("vegan mayonnaise", "1:1"),
            o("mashed avocado", "1:1", "for sandwiches"),
        ]),
        ("bread flour", [
            o("all-purpose flour", "1:1", "slightly less chew", ["celiac"]),
            o("gluten-free bread flour blend", "1:1", "follow the blend's hydration"),
        ]),
        ("flour", [
            o("gluten-free 1:1 flour blend", "1:1", "one with xanthan gum"),
            o("oat flour", "1:1 by weight", "certified gluten-free; denser crumb"),
            o("almond flour", "1:1 by weight", "moister; not for yeast breads", ["nut_free"]),
        ]),
        ("cornstarch", [
            o("arrowroot", "1:1", "add at the end; not for dairy sauces"),
            o("tapioca starch", "1:1", "glossy"),
            o("all-purpose flour", "2:1", "cook out the raw taste", ["celiac"]),
        ]),
        ("baking powder", [
            o("baking soda + cream of tartar", "¼ tsp + ½ tsp", "per tsp of baking powder; bake at once"),
        ]),
        ("panko", [
            o("gluten-free breadcrumbs", "1:1"),
            o("crushed gluten-free cornflakes", "1:1", "most brands carry barley malt"),
            o("crushed rice crackers", "1:1"),
            o("ground almonds", "1:1", "browns fast", ["nut_free"]),
        ]),
        ("breadcrumb", [
            o("gluten-free breadcrumbs", "1:1"),
            o("crushed gluten-free cornflakes", "1:1", "most brands carry barley malt"),
            o("crushed rice crackers", "1:1"),
            o("rolled oats, pulsed", "1:1", "certified gluten-free"),
        ]),
        ("soy sauce", [
            o("tamari", "1:1", "gluten-free; check the label"),
            o("coconut aminos", "1:1", "sweeter, less salt; soy-free"),
        ]),
        ("worcestershire", [
            o("gluten-free Worcestershire", "1:1", "check the label; Lea & Perrins Canada is GF", ["vegetarian", "vegan"]),
            o("tamari + vinegar + pinch of sugar", "1:1", "no anchovy"),
        ]),
        ("hoisin", [
            o("tamari + honey + rice vinegar", "2:1:1", "gluten-free", ["vegan"]),
            o("tamari + maple syrup + rice vinegar", "2:1:1", "gluten-free, vegan"),
        ]),
        ("oyster sauce", [
            o("gluten-free oyster sauce", "1:1", "check the label", ["vegetarian", "vegan", "shellfish_free"]),
            o("tamari + sugar", "1 tbsp + ½ tsp", "vegetarian"),
        ]),
        ("fish sauce", [
            o("tamari + lime juice", "1:1", "vegetarian"),
            o("anchovy paste, thinned", "½ tsp per tbsp", "", ["vegetarian", "vegan"]),
        ]),
        ("mirin", [
            o("rice vinegar + sugar", "1 tbsp + ½ tsp", "alcohol-free"),
            o("sake + sugar", "1 tbsp + ½ tsp", "", ["alcohol_free"]),
        ]),
        ("white wine", [
            o("chicken stock + white wine vinegar", "1 cup + 1 tbsp", "alcohol-free", ["vegetarian", "vegan"]),
            o("vegetable stock + white wine vinegar", "1 cup + 1 tbsp", "alcohol-free"),
            o("verjus", "1:1", "alcohol-free"),
        ]),
        ("red wine", [
            o("beef stock + red wine vinegar", "1 cup + 1 tbsp", "alcohol-free", ["vegetarian", "vegan"]),
            o("mushroom stock + red wine vinegar", "1 cup + 1 tbsp", "alcohol-free"),
            o("pomegranate juice", "1:1", "sweeter"),
        ]),
        ("wine", [
            o("stock + a splash of vinegar", "1 cup + 1 tbsp", "alcohol-free"),
            o("verjus", "1:1", "alcohol-free"),
        ]),
        ("beer", [
            o("gluten-free beer", "1:1", "", ["alcohol_free"]),
            o("stock + sparkling water", "½ + ½", "alcohol-free; loses the malt note"),
        ]),
        ("honey", [
            o("maple syrup", "1:1", "vegan"),
            o("agave", "¾ per cup", "vegan; sweeter"),
        ]),
        ("shallot", [
            o("onion + a little garlic", "½ small onion per shallot", "milder shallot note lost"),
            o("red onion", "1:1", "sharper"),
        ]),
        ("onion", [
            o("shallots", "2 per onion", "sweeter"),
            o("leek, white part", "1:1", "milder"),
            o("scallions", "4 per onion", "add late"),
        ]),
        ("garlic", [
            o("garlic powder", "⅛ tsp per clove", "add with the liquids"),
            o("shallot", "1 per 2 cloves", "milder"),
        ]),
        ("lemon juice", [
            o("lime juice", "1:1"),
            o("white wine vinegar", "½ the amount", "sharper"),
        ]),
        ("lime juice", [o("lemon juice", "1:1")]),
        ("tomato paste", [
            o("tomato sauce, reduced", "3:1", "simmer down"),
            o("ketchup", "1:1", "sweeter"),
        ]),
        ("chicken stock", [
            o("vegetable stock", "1:1", "vegetarian"),
            o("water + gluten-free bouillon", "1 cup + 1 tsp", "most cubes hide wheat — check the label"),
        ]),
        ("beef stock", [
            o("mushroom stock", "1:1", "vegetarian; deep"),
            o("vegetable stock", "1:1", "lighter"),
        ]),
        ("bacon", [
            o("turkey bacon", "1:1", "pork-free", ["vegetarian", "vegan"]),
            o("smoked tempeh", "1:1", "vegan"),
            o("smoked paprika", "½ tsp per rasher", "for the smoke only"),
        ]),
        ("pasta", [
            o("gluten-free pasta", "1:1", "cook a minute less"),
            o("rice noodles", "1:1", "gluten-free"),
            o("zucchini noodles", "1:1", "do not boil"),
        ]),
        ("couscous", [
            o("quinoa", "1:1", "gluten-free"),
            o("millet", "1:1", "gluten-free"),
            o("rice", "1:1"),
        ]),
        ("almond", [
            o("sunflower seeds", "1:1", "nut-free"),
            o("pumpkin seeds", "1:1", "nut-free"),
        ]),
        ("shrimp", [
            o("scallops", "1:1", "", ["vegetarian", "vegan", "shellfish_free"]),
            o("firm white fish, cubed", "1:1", "", ["vegetarian", "vegan"]),
            o("firm tofu, cubed", "1:1", "press first"),
        ]),
    ]

    /// Equipment swaps: term → options with a note.
    static let equipmentTable: [(String, [Option])] = [
        ("dutch oven", [o("heavy lidded pot", "", "add 15–20 minutes for a braise"),
                        o("deep skillet + foil lid", "", "watch the liquid")]),
        ("stand mixer", [o("hand mixer", "", "double the beating time"),
                         o("wooden spoon and patience", "", "for doughs, knead by hand")]),
        ("food processor", [o("blender", "", "in batches; do not over-process"),
                            o("sharp knife", "", "finely chop by hand")]),
        ("mandoline", [o("sharp knife", "", "slice as thinly and evenly as you can"),
                       o("vegetable peeler", "", "for ribbons")]),
        ("springform", [o("round cake tin, lined", "", "line with a parchment sling to lift out")]),
        ("cast iron", [o("heavy stainless skillet", "", "preheat well")]),
        ("sous vide", [o("oven at the lowest setting", "", "in a sealed bag in a water bath; less precise")]),
        ("thermometer", [o("the touch test", "", "or cut and look; err on the side of longer")]),
        ("pizza stone", [o("inverted baking sheet", "", "preheat 30 minutes")]),
        ("wok", [o("large skillet", "", "cook in smaller batches to keep the heat")]),
        ("grill", [o("grill pan", "", "or the broiler, close to the element")]),
    ]

    private static func find(_ table: [(String, [Option])], _ name: String) -> Match? {
        let key = ShoppingMerge.normaliseName(name)
        if key.isEmpty { return nil }
        for (term, options) in table where Density.hasTerm(key, term) {
            return Match(term: term, options: options)
        }
        return nil
    }

    /// The first table term found in the ingredient name, with its options.
    static func lookup(_ name: String) -> Match? { find(table, name) }

    /// `lookup` keeping only the options safe for every constraint given.
    static func forConstraints(_ name: String, constraints: [String]) -> Match? {
        guard var found = lookup(name) else { return nil }
        let wanted = Set(constraints)
        found.options = found.options.filter { $0.avoid.allSatisfy { !wanted.contains($0) } }
        return found
    }

    static func equipmentLookup(_ name: String) -> Match? { find(equipmentTable, name) }
}
