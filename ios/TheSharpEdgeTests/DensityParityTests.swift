import XCTest
@testable import TheSharpEdge

/// `Density` converts to grams, builds a baker's formula and scales between tins on
/// the iPad with no server in the loop, so the shared fixtures are its specification.
final class DensityParityTests: XCTestCase {

    struct GramsArgs: Decodable { let amount: Double; let unit: String; let name: String }
    struct GramsExpect: Decodable { let grams: Double?; let display: String? }

    func testToGramsMatchesTheServer() {
        forEachCase("density.to_grams") { (id, args: GramsArgs, expect: GramsExpect, tol) in
            let got = Density.toGrams(args.amount, unit: args.unit, name: args.name)
            if let want = expect.grams {
                XCTAssertEqual(try XCTUnwrap(got, id), want, accuracy: tol ?? 0.01, id)
            } else {
                XCTAssertNil(got, id)
            }
            XCTAssertEqual(Density.gramsDisplay(args.amount, unit: args.unit, name: args.name), expect.display, id)
        }
    }

    struct BakersArgs: Decodable { let ingredients: [Ingredient] }
    struct RowOut: Decodable { let name: String; let grams: Double?; let percent: Double? }
    struct FormulaOut: Decodable {
        let flourG: Double
        let hydration: Double
        let rows: [RowOut]
        enum CodingKeys: String, CodingKey { case flourG = "flour_g", hydration, rows }
    }

    func testBakersPercentMatchesTheServer() {
        forEachCase("density.bakers_percent") { (id, args: BakersArgs, expect: FormulaOut?, tol) in
            let got = Density.bakersPercent(args.ingredients)
            guard let want = expect else { XCTAssertNil(got, id); return }
            let formula = try XCTUnwrap(got, id)
            let t = tol ?? 0.05
            XCTAssertEqual(formula.flourG, want.flourG, accuracy: t, id)
            XCTAssertEqual(formula.hydration, want.hydration, accuracy: t, id)
            XCTAssertEqual(formula.rows.count, want.rows.count, id)
            for (row, wantRow) in zip(formula.rows, want.rows) {
                XCTAssertEqual(row.name, wantRow.name, id)
                switch (row.grams, wantRow.grams) {
                case let (g?, w?): XCTAssertEqual(g, w, accuracy: t, "\(id) grams \(row.name)")
                case (nil, nil): break
                default: XCTFail("\(id): grams for \(row.name) — got \(String(describing: row.grams)), want \(String(describing: wantRow.grams))")
                }
                switch (row.percent, wantRow.percent) {
                case let (p?, w?): XCTAssertEqual(p, w, accuracy: t, "\(id) percent \(row.name)")
                case (nil, nil): break
                default: XCTFail("\(id): percent for \(row.name) — got \(String(describing: row.percent)), want \(String(describing: wantRow.percent))")
                }
            }
        }
    }

    struct PanIn: Decodable {
        let shape: String
        let diameter_cm: Double?
        let side_cm: Double?
        let width_cm: Double?
        let length_cm: Double?

        var pan: Density.Pan? {
            guard let s = Density.Pan.Shape(rawValue: shape) else { return nil }
            return Density.Pan(shape: s, diameterCm: diameter_cm ?? 0, sideCm: side_cm ?? 0,
                               widthCm: width_cm ?? 0, lengthCm: length_cm ?? 0)
        }
    }
    struct PanArgs: Decodable { let from: PanIn; let to: PanIn }

    func testPanFactorMatchesTheServer() {
        forEachCase("density.pan_factor") { (id, args: PanArgs, expect: Double, tol) in
            let from = try XCTUnwrap(args.from.pan, id)
            let to = try XCTUnwrap(args.to.pan, id)
            XCTAssertEqual(Density.panFactor(from: from, to: to), expect, accuracy: tol ?? 0.005, id)
        }
    }
}
