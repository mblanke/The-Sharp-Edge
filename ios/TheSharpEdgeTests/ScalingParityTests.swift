import XCTest
@testable import TheSharpEdge

/// `ScalingEngine` is the oldest of the Swift/Python mirrors and the only one that was
/// already claimed to be bit-identical. Pinning it first proves the harness works
/// against code nobody suspects, before Stage 1 points it at fresh ports.
final class ScalingParityTests: XCTestCase {

    func testFormatAmountMatchesTheServer() {
        forEachCase("scaling.format_amount") { (id, args: ValueUnitArg, expect: String, _) in
            XCTAssertEqual(
                ScalingEngine.formatAmount(args.value, unit: args.unit), expect,
                "format_amount(\(args.value), \"\(args.unit)\") — case \(id)")
        }
    }

    /// JSON has no NaN or Infinity, so the fixture names the value and each port maps
    /// it to its own constant. This one matters most here: both `Int(...)` calls in
    /// `formatAmount` are traps in Swift, so before the guard these cases crashed the
    /// app rather than failing a test.
    struct TokenUnitArg: Decodable { let value: String; let unit: String }

    func testFormatAmountSurvivesAValueThatIsNotANumber() {
        let tokens: [String: Double] = ["nan": .nan, "inf": .infinity, "-inf": -.infinity]
        forEachCase("scaling.format_amount_nonfinite") { (id, args: TokenUnitArg, expect: String, _) in
            let value = try XCTUnwrap(tokens[args.value], "unknown token in \(id)")
            XCTAssertEqual(ScalingEngine.formatAmount(value, unit: args.unit), expect, id)
        }
    }

    struct ConvertArgs: Decodable { let amount: Double; let unit: String; let system: String }
    struct ConvertExpect: Decodable { let amount: Double; let unit: String; let display: String }

    func testConvertAmountMatchesTheServer() {
        forEachCase("scaling.convert_amount") { (id, args: ConvertArgs, expect: ConvertExpect, tolerance) in
            let system = try XCTUnwrap(UnitSystem(rawValue: args.system), "unknown system in \(id)")
            let (amount, unit) = ScalingEngine.convertAmount(args.amount, unit: args.unit, system: system)
            XCTAssertEqual(amount, expect.amount, accuracy: tolerance ?? 0.001, id)
            XCTAssertEqual(unit, expect.unit, id)
            XCTAssertEqual(ScalingEngine.convertDisplay(args.amount, unit: args.unit, system: system),
                           expect.display, id)
        }
    }

    /// CLAUDE.md §8: quantities render as unicode kitchen fractions, never decimals.
    func testNoScaledQuantityEverRendersADecimalPoint() {
        forEachCase("scaling.format_amount") { (id, args: ValueUnitArg, _: String, _) in
            let rendered = ScalingEngine.formatAmount(args.value, unit: args.unit)
            XCTAssertFalse(rendered.contains("."), "\(id) rendered a decimal: \(rendered)")
        }
    }
}

/// Guards the harness itself.
final class FixtureHygieneTests: XCTestCase {

    /// Mirrors `CONSUMED` in api/tests/test_parity_fixtures.py. A fixture that no Swift
    /// test reads is worse than no fixture — it looks like the port is covered.
    static let consumed: Set<String> = [
        "scaling.format_amount",
        "scaling.format_amount_nonfinite",
        "scaling.convert_amount",
        "shopping.normalise_name",
        "shopping.check_gluten",
        "shopping.merge_lines",
        "shopping.as_text",
        "aisles.classify_aisle",
        "aisles.aisle_rank",
        "ingredients.strip_diacritics",
        "ingredients.normalise_spoken",
        "ingredients.parse_ingredient",
        "passage_import.parse_passage",
        "ingredients.split_run_on",
        "ingredients.slugify",
        "ingredients.match_category",
        "menu_structure.default_structure",
        "menu_structure.portion_for",
        "menu_structure.quantify",
        "menu_structure.validate",
        "pantry.missing_ingredients",
        "pantry.rank_recipes",
        "density.to_grams",
        "density.bakers_percent",
        "density.pan_factor",
        "gf_audit.scan_ingredients",
        "gf_audit.is_separator",
        "gf_audit.scanned",
        "constraints.evaluate",
        "tile.tileSeed",
        "menu_grammar.classify",
        "menu_grammar.check",
        "menu_grammar.servings_for",
        "equipment.recipe_volume_ml",
        "equipment.scale_ceiling",
        "equipment.missing_equipment",
        "equipment.cross_contamination",
        "substitutions.lookup",
        "substitutions.for_constraints",
        "substitutions.equipment",
        "season.in_season",
        "season.score",
        "season.whats_good",
        "knives.steel_family",
        "knives.status",
        "orchestrate.plan",
        "orchestrate.current_entry",
    ]

    func testFixtureDirectoryIsReachable() throws {
        var isDir: ObjCBool = false
        let exists = FileManager.default.fileExists(
            atPath: SharedFixtures.directory.path, isDirectory: &isDir)
        XCTAssertTrue(exists && isDir.boolValue, """
            Could not find shared/fixtures at \(SharedFixtures.directory.path).
            These tests read the source tree via #filePath and must run on a simulator.
            """)
    }

    /// Mirrors `PENDING_PORTS` in the Python test: fixtures whose reference lives in
    /// another language and whose Swift port is still owed. Writing the port moves the
    /// name into `consumed`.
    static let pendingPorts: Set<String> = []

    func testEveryFixtureOnDiskIsConsumedBySomeTest() throws {
        let orphans = try SharedFixtures.allNames()
            .subtracting(Self.consumed)
            .subtracting(Self.pendingPorts)
        XCTAssertTrue(orphans.isEmpty, """
            Fixture files with no Swift test reading them: \(orphans.sorted()).
            Add a test, or delete the file. Silent orphans are how the gluten list drifted.
            """)
    }

    func testEveryConsumedFixtureExists() throws {
        let missing = Self.consumed.subtracting(try SharedFixtures.allNames())
        XCTAssertTrue(missing.isEmpty, """
            Tests expect fixtures that do not exist: \(missing.sorted()).
            Run: python api/scripts/dump_fixtures.py
            """)
    }
}
