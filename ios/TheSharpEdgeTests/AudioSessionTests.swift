import XCTest
@testable import TheSharpEdge

/// The bug this file exists for: `SpeechRecognizerService.stop()` called
/// `setActive(false)` with no ownership check, so ending dictation cut off a step that
/// `Speech` was still reading aloud. Claims are counted now, and the session is only
/// released when the last one goes.
@MainActor
final class KitchenAudioSessionTests: XCTestCase {

    override func setUp() {
        super.setUp()
        // No audio hardware worth configuring in the simulator; the bookkeeping is the part
        // under test, and it is the part that was wrong.
        KitchenAudioSession.isEnabled = false
        KitchenAudioSession.resetForTesting()
    }

    override func tearDown() {
        KitchenAudioSession.resetForTesting()
        KitchenAudioSession.isEnabled = true
        super.tearDown()
    }

    func testReleasingOneClaimLeavesTheOtherHolding() {
        KitchenAudioSession.claim(.speaking)
        KitchenAudioSession.claim(.listening)

        KitchenAudioSession.release(.listening)

        XCTAssertEqual(KitchenAudioSession.claims, [.speaking],
                       "dictation stopping must not take the session from a step being read aloud")
    }

    func testTheLastReleaseGivesTheSessionBack() {
        KitchenAudioSession.claim(.speaking)
        KitchenAudioSession.claim(.listening)
        KitchenAudioSession.release(.listening)
        KitchenAudioSession.release(.speaking)

        XCTAssertTrue(KitchenAudioSession.claims.isEmpty)
    }

    func testClaimingTwiceIsOneClaim() {
        // `speak()` claims on every utterance; reading three steps must not need three
        // releases before the session comes back.
        KitchenAudioSession.claim(.speaking)
        KitchenAudioSession.claim(.speaking)

        KitchenAudioSession.release(.speaking)

        XCTAssertTrue(KitchenAudioSession.claims.isEmpty)
    }

    func testReleasingSomethingNeverClaimedDoesNothing() {
        KitchenAudioSession.claim(.speaking)

        KitchenAudioSession.release(.listening)

        XCTAssertEqual(KitchenAudioSession.claims, [.speaking])
    }
}
