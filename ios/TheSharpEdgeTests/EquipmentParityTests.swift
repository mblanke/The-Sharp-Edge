import XCTest
@testable import TheSharpEdge

/// `Equipment` clamps the scale stepper and flags shared gear on the iPad with no
/// server in the loop (local notebook mode), so the shared fixtures are its
/// specification. GF is load-bearing (CLAUDE.md §1).
final class EquipmentParityTests: XCTestCase {

    struct ItemIn: Decodable {
        let kind: String
        let name: String?
        let capacity_ml: Double?
        let count: Int?
        let gf_dedicated: Bool?

        var item: Equipment.Item {
            Equipment.Item(kind: kind, name: name ?? "", capacityMl: capacity_ml ?? 0,
                           count: count ?? 1, gfDedicated: gf_dedicated ?? false)
        }
    }
    struct NeedIn: Decodable, Equatable {
        let kind: String
        let name: String?
        let min_capacity_ml: Double?
        let step_index: Int?

        var need: Equipment.Need {
            Equipment.Need(kind: kind, name: name, minCapacityMl: min_capacity_ml, stepIndex: step_index)
        }
    }

    struct IngredientsArg: Decodable { let ingredients: [Ingredient] }
    struct VolumeOut: Decodable { let ml: Double; let complete: Bool }

    func testRecipeVolumeMatchesTheServer() {
        forEachCase("equipment.recipe_volume_ml") { (id, args: IngredientsArg, expect: VolumeOut, tol) in
            let got = Equipment.recipeVolumeMl(args.ingredients)
            XCTAssertEqual(got.ml, expect.ml, accuracy: tol ?? 0.05, id)
            XCTAssertEqual(got.complete, expect.complete, id)
        }
    }

    struct CeilingArgs: Decodable { let ingredients: [Ingredient]; let inventory: [ItemIn] }
    struct CeilingOut: Decodable {
        let max_factor: Double?
        let limiting: String?
        let capacity_ml: Double?
        let volume_ml: Double
        let complete: Bool
    }

    func testScaleCeilingMatchesTheServer() {
        forEachCase("equipment.scale_ceiling") { (id, args: CeilingArgs, expect: CeilingOut, tol) in
            let got = Equipment.scaleCeiling(args.ingredients, inventory: args.inventory.map(\.item))
            let t = tol ?? 0.05
            switch (got.maxFactor, expect.max_factor) {
            case let (g?, w?): XCTAssertEqual(g, w, accuracy: t, id)
            case (nil, nil): break
            default: XCTFail("\(id): max_factor \(String(describing: got.maxFactor)) vs \(String(describing: expect.max_factor))")
            }
            switch (got.capacityMl, expect.capacity_ml) {
            case let (g?, w?): XCTAssertEqual(g, w, accuracy: t, id)
            case (nil, nil): break
            default: XCTFail("\(id): capacity_ml mismatch")
            }
            XCTAssertEqual(got.volumeMl, expect.volume_ml, accuracy: t, id)
            XCTAssertEqual(got.limiting, expect.limiting, id)
            XCTAssertEqual(got.complete, expect.complete, id)
        }
    }

    struct NeedsArgs: Decodable { let needs: [NeedIn]; let inventory: [ItemIn] }

    func testMissingEquipmentMatchesTheServer() {
        forEachCase("equipment.missing_equipment") { (id, args: NeedsArgs, expect: [NeedIn], _) in
            let got = Equipment.missingEquipment(args.needs.map(\.need), inventory: args.inventory.map(\.item))
            XCTAssertEqual(got, expect.map(\.need), id)
        }
    }

    struct ContaminationOut: Decodable, Equatable { let step_index: Int?; let kind: String; let name: String }

    func testCrossContaminationMatchesTheServer() {
        forEachCase("equipment.cross_contamination") { (id, args: NeedsArgs, expect: [ContaminationOut], _) in
            let got = Equipment.crossContamination(args.needs.map(\.need), inventory: args.inventory.map(\.item))
                .map { ContaminationOut(step_index: $0.stepIndex, kind: $0.kind, name: $0.name) }
            XCTAssertEqual(got, expect, id)
        }
    }
}
