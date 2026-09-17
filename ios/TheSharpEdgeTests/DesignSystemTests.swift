import SwiftUI
import UIKit
import XCTest
@testable import TheSharpEdge

/// The design system's promises: every type size rides a Dynamic Type style, no
/// fixed font size can come back into the app, and the haptic verbs are safe to call
/// from anywhere.
final class DesignSystemTests: XCTestCase {

    /// Every design size the app uses and the built-in style it rides on. A new size
    /// has to be added here, which is the moment to ask whether it is needed.
    func testEveryDesignSizeMapsToATextStyle() {
        let expected: [(CGFloat, Font.TextStyle)] = [
            (11, .caption2), (12, .caption), (13, .footnote), (14, .subheadline), (15, .subheadline),
            (16, .callout), (17, .body), (18, .body), (20, .title3), (22, .title2), (24, .title2),
            (26, .title), (28, .title), (30, .title), (32, .title), (34, .largeTitle), (36, .largeTitle),
            (40, .largeTitle), (44, .largeTitle),
        ]
        for (size, style) in expected {
            XCTAssertEqual(Typography.textStyle(for: size), style, "design size \(size)")
        }
    }

    /// A bigger design size never lands on a smaller style.
    func testTheMappingIsMonotonic() {
        var previous: CGFloat = 0
        for size in stride(from: CGFloat(8), through: 60, by: 0.5) {
            let points = UIFont.preferredFont(forTextStyle: Self.uiStyle(Typography.textStyle(for: size))).pointSize
            XCTAssertGreaterThanOrEqual(points, previous, "design size \(size)")
            previous = points
        }
    }

    /// `Typography.symbol` is a text style too, so icons scale with the text beside them.
    func testSymbolsRideTextStyles() {
        XCTAssertEqual(Typography.textStyle(for: 18), .body)
        XCTAssertEqual(Typography.textStyle(for: 13), .footnote)
        _ = Typography.symbol(18, weight: .bold)
    }

    /// Scans the app's sources for `.system(size:)`: a fixed size ignores the Larger
    /// Text setting a cook relies on in the kitchen. Read from the source tree via
    /// `#filePath`, like the parity fixtures, so this runs on the simulator.
    func testNoFixedFontSizesInTheAppSources() throws {
        let ios = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent()   // TheSharpEdgeTests
            .deletingLastPathComponent()   // ios
        var offenders: [String] = []
        for folder in ["TheSharpEdge", "TheSharpEdgeShared", "TheSharpEdgeWidgets", "TheSharpEdgeWatch"] {
            let root = ios.appendingPathComponent(folder)
            guard let files = FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil) else { continue }
            for case let url as URL in files where url.pathExtension == "swift" {
                let text = try String(contentsOf: url, encoding: .utf8)
                for (n, line) in text.components(separatedBy: "\n").enumerated()
                where line.contains("font(.system(size") || line.contains("Font.system(size") {
                    offenders.append("\(folder)/\(url.lastPathComponent):\(n + 1)")
                }
            }
        }
        XCTAssertTrue(offenders.isEmpty, "fixed font sizes do not scale with Dynamic Type: \(offenders)")
    }

    /// Feedback generators are main-thread objects; the verbs must be callable from a
    /// background task (a save completing, a timer firing) without trapping.
    func testHapticsDoNotCrashOffTheMainThread() {
        let fired = expectation(description: "every verb ran")
        DispatchQueue.global(qos: .userInitiated).async {
            Haptics.tap()
            Haptics.select()
            Haptics.success()
            Haptics.warning()
            Haptics.done()
            DispatchQueue.main.async { fired.fulfill() }
        }
        wait(for: [fired], timeout: 2)
    }

    func testTheTimerRingTurnsOchreInsideTheLastMinute() {
        XCTAssertFalse(TimerRing.isUrgent(remaining: 61, done: false))
        XCTAssertTrue(TimerRing.isUrgent(remaining: 60, done: false))
        XCTAssertTrue(TimerRing.isUrgent(remaining: 600, done: true))
        XCTAssertEqual(TimerRing.fraction(remaining: 30, total: 120), 0.25)
        XCTAssertEqual(TimerRing.fraction(remaining: 0, total: 120), 0)
        XCTAssertEqual(TimerRing.fraction(remaining: 10, total: 0), 0, "a zero-length timer draws nothing")
    }

    private static func uiStyle(_ style: Font.TextStyle) -> UIFont.TextStyle {
        switch style {
        case .largeTitle: return .largeTitle
        case .title: return .title1
        case .title2: return .title2
        case .title3: return .title3
        case .headline: return .headline
        case .subheadline: return .subheadline
        case .body: return .body
        case .callout: return .callout
        case .footnote: return .footnote
        case .caption: return .caption1
        case .caption2: return .caption2
        @unknown default: return .body
        }
    }
}
