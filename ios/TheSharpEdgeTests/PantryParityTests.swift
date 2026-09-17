import XCTest
@testable import TheSharpEdge

/// `Pantry` ranks "what can I make" on the iPad with no server in the loop (local
/// notebook mode), so the shared fixtures are its specification.
final class PantryParityTests: XCTestCase {

    struct MissingArgs: Decodable {
        let ingredients: [Ingredient]
        let pantry: [String]
    }

    func testMissingIngredientsMatchTheServer() {
        forEachCase("pantry.missing_ingredients") { (id, args: MissingArgs, expect: [String], _) in
            XCTAssertEqual(Pantry.missingIngredients(args.ingredients, pantry: args.pantry), expect, id)
        }
    }

    struct RecipeIn: Decodable {
        let slug: String
        let title: String
        let noscale: Bool?
        let ingredients: [Ingredient]
    }
    struct RankArgs: Decodable {
        let recipes: [RecipeIn]
        let pantry: [String]
        let maxMissing: Int?
        enum CodingKeys: String, CodingKey { case recipes, pantry, maxMissing = "max_missing" }
    }
    struct RankedOut: Decodable {
        let slug: String
        let missing: Int
        let missingNames: [String]
        enum CodingKeys: String, CodingKey { case slug, missing, missingNames = "missing_names" }
    }

    func testRankRecipesMatchesTheServer() {
        forEachCase("pantry.rank_recipes") { (id, args: RankArgs, expect: [RankedOut], _) in
            let candidates = args.recipes.map {
                Pantry.Candidate(slug: $0.slug, title: $0.title, noscale: $0.noscale ?? false,
                                 ingredients: $0.ingredients)
            }
            let got = Pantry.rank(candidates, pantry: args.pantry, maxMissing: args.maxMissing)
            let want = expect.map { Pantry.Ranked(slug: $0.slug, missing: $0.missing, missingNames: $0.missingNames) }
            XCTAssertEqual(got, want, id)
        }
    }
}
