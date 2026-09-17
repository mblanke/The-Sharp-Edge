import XCTest
@testable import TheSharpEdge

/// Proves the test target exists, links the app, and can see internal types.
/// Everything in Stage 0 of the local-notebook work gates on this file compiling.
final class TargetSmokeTests: XCTestCase {

    func testTheTestTargetCanSeeTheAppModule() {
        // ScalingEngine is the app's own type; if this resolves, @testable import works.
        XCTAssertEqual(ScalingEngine.formatAmount(0.75, unit: "cup"), "¾ cup")
    }

    func testKitchenFractionsNeverRenderAsDecimals() {
        // CLAUDE.md §8: "0.75 is a bug; ¾ is correct."
        XCTAssertFalse(ScalingEngine.formatAmount(0.75, unit: "cup").contains("0.75"))
    }

    /// The tests run inside the app, so `Bundle.main` is the built app: the widget
    /// extension has to be in its PlugIns folder or the Home Screen never offers it.
    func testTheWidgetExtensionIsEmbeddedInTheApp() throws {
        let plugins = try XCTUnwrap(Bundle.main.builtInPlugInsURL)
        let names = (try? FileManager.default.contentsOfDirectory(atPath: plugins.path)) ?? []
        XCTAssertTrue(names.contains("TheSharpEdgeWidgets.appex"), "PlugIns holds \(names)")
    }

    func testTheWatchAppIsEmbeddedInTheApp() {
        let watch = Bundle.main.bundleURL.appendingPathComponent("Watch/TheSharpEdgeWatch.app")
        XCTAssertTrue(FileManager.default.fileExists(atPath: watch.path), "no watch app at \(watch.path)")
    }

    /// The App Group is the whole bridge to the widgets. The simulator honours the
    /// entitlement without a profile, so a nil container here means the entitlements
    /// file fell off the target.
    func testTheAppGroupIsEntitled() {
        XCTAssertEqual(AppGroup.id, "group.com.blanke.thesharpedge")
        XCTAssertNotNil(AppGroup.containerURL)
        XCTAssertNotNil(WidgetSnapshot.url)
    }

    func testTheURLSchemeIsDeclared() throws {
        let types = try XCTUnwrap(Bundle.main.object(forInfoDictionaryKey: "CFBundleURLTypes") as? [[String: Any]])
        let schemes = types.flatMap { $0["CFBundleURLSchemes"] as? [String] ?? [] }
        XCTAssertEqual(schemes, [Route.scheme])
        XCTAssertEqual(Bundle.main.object(forInfoDictionaryKey: "NSSupportsLiveActivities") as? Bool, true)
        XCTAssertEqual((Bundle.main.object(forInfoDictionaryKey: "UIApplicationSceneManifest") as? [String: Any])?["UIApplicationSupportsMultipleScenes"] as? Bool, true)
    }
}
