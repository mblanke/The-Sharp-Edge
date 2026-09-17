import AVFoundation
import XCTest
@testable import TheSharpEdge

/// Speech output against a spy synthesiser and a scratch UserDefaults suite. No audio
/// session is touched: the simulator has no speaker worth testing against, and the
/// behaviour that matters is what gets handed to the synthesiser.
@MainActor
final class SpeechTests: XCTestCase {
    private final class SpySynthesizer: SpeechSynthesizing {
        var spoken: [AVSpeechUtterance] = []
        var stops = 0
        var isSpeaking = false
        weak var delegate: AVSpeechSynthesizerDelegate?

        func speak(_ utterance: AVSpeechUtterance) {
            spoken.append(utterance)
            isSpeaking = true
        }

        @discardableResult
        func stopSpeaking(at boundary: AVSpeechBoundary) -> Bool {
            stops += 1
            let was = isSpeaking
            isSpeaking = false
            return was
        }
    }

    private var defaults: UserDefaults!
    private var suite = ""

    override func setUp() {
        super.setUp()
        suite = "SpeechTests.\(UUID().uuidString)"
        defaults = UserDefaults(suiteName: suite)
        defaults.removePersistentDomain(forName: suite)
    }

    override func tearDown() {
        defaults.removePersistentDomain(forName: suite)
        super.tearDown()
    }

    private func make(_ spy: SpySynthesizer = SpySynthesizer()) -> (Speech, SpySynthesizer) {
        (Speech(synthesizer: spy, defaults: defaults, configuresAudioSession: false), spy)
    }

    func testUtteranceCarriesTheLanguageAndRate() {
        let (speech, spy) = make()
        speech.rate = 1.2
        speech.speak("  Bring to a simmer.  ", lang: "fr")

        XCTAssertEqual(spy.spoken.count, 1)
        let u = spy.spoken[0]
        XCTAssertEqual(u.speechString, "Bring to a simmer.")
        XCTAssertEqual(u.rate, AVSpeechUtteranceDefaultSpeechRate * 1.2, accuracy: 0.001)
        XCTAssertTrue(speech.isSpeaking)

        // The simulator ships compact voices for every lexicon language; when it
        // does, the voice must match. Elsewhere the OS fallback is still a voice.
        if AVSpeechSynthesisVoice.speechVoices().contains(where: { $0.language.hasPrefix("fr") }) {
            XCTAssertTrue(u.voice?.language.hasPrefix("fr") == true, "got \(u.voice?.language ?? "nil")")
        } else {
            XCTAssertNotNil(u.voice)
        }
    }

    func testPreferredVoiceHonoursEveryLexiconLanguage() {
        let (speech, _) = make()
        let installed = AVSpeechSynthesisVoice.speechVoices()
        for lang in CaptureLanguage.allCases {
            let voice = speech.preferredVoice(for: lang.rawValue)
            if installed.contains(where: { $0.language.hasPrefix(lang.rawValue) }) {
                XCTAssertEqual(voice?.language.prefix(2).lowercased(), lang.rawValue, "voice for \(lang)")
            }
        }
        // a full tag works too, and the best-quality voice wins among equals
        if let en = speech.preferredVoice(for: "en-US") {
            let quality = en.quality.rawValue
            let sameLanguage = installed.filter { $0.language.lowercased().hasPrefix("en") }
            XCTAssertEqual(quality, sameLanguage.map(\.quality.rawValue).max() ?? quality)
        }
    }

    func testInterruptStopsTheCurrentUtteranceFirst() {
        let (speech, spy) = make()
        speech.speak("first", lang: "en", interrupt: false)
        XCTAssertEqual(spy.stops, 0)
        speech.speak("second", lang: "en")
        XCTAssertEqual(spy.stops, 1)
        XCTAssertEqual(spy.spoken.map(\.speechString), ["first", "second"])

        // the interrupted utterance's late cancel must not clear speaking for its replacement
        speech.speechSynthesizer(AVSpeechSynthesizer(), didCancel: spy.spoken[0])
        XCTAssertTrue(speech.isSpeaking)
        speech.speechSynthesizer(AVSpeechSynthesizer(), didFinish: spy.spoken[1])
        XCTAssertFalse(speech.isSpeaking)
    }

    func testStopCancelsAndClearsSpeaking() {
        let (speech, spy) = make()
        speech.speak("a long step", lang: "de")
        XCTAssertTrue(speech.isSpeaking)
        speech.stop()
        XCTAssertEqual(spy.stops, 2) // the interrupting speak, then the stop
        XCTAssertFalse(spy.isSpeaking)
        XCTAssertFalse(speech.isSpeaking)
    }

    func testDisabledMeansNoOp() {
        let (speech, spy) = make()
        speech.isEnabled = false
        speech.speak("quiet please", lang: "en")
        XCTAssertTrue(spy.spoken.isEmpty)
        XCTAssertFalse(speech.isSpeaking)

        speech.isEnabled = true
        speech.speak("now", lang: "en")
        XCTAssertEqual(spy.spoken.count, 1)
    }

    func testEmptyTextIsIgnored() {
        let (speech, spy) = make()
        speech.speak("   \n", lang: "ro")
        XCTAssertTrue(spy.spoken.isEmpty)
        XCTAssertFalse(speech.isSpeaking)
    }

    func testPrefsRoundTripThroughTheInjectedSuite() {
        let (first, _) = make()
        XCTAssertTrue(first.isEnabled, "on by default")
        XCTAssertEqual(first.rate, 1)
        first.isEnabled = false
        first.rate = 1.3

        XCTAssertEqual(defaults.bool(forKey: Speech.Keys.enabled), false)
        XCTAssertEqual(defaults.double(forKey: Speech.Keys.rate), 1.3, accuracy: 0.0001)

        let (second, spy) = make()
        XCTAssertFalse(second.isEnabled)
        XCTAssertEqual(second.rate, 1.3, accuracy: 0.0001)
        second.isEnabled = true
        second.speak("x", lang: "en")
        XCTAssertEqual(spy.spoken[0].rate, AVSpeechUtteranceDefaultSpeechRate * 1.3, accuracy: 0.001)
    }

    func testRateIsClampedOnTheWayInAndOut() {
        defaults.set(9.0, forKey: Speech.Keys.rate)
        let (speech, _) = make()
        XCTAssertEqual(speech.rate, 2)
        speech.rate = 0.1
        XCTAssertEqual(speech.rate, 0.5)
        XCTAssertEqual(defaults.double(forKey: Speech.Keys.rate), 0.5)
        XCTAssertEqual(Speech.utteranceRate(for: 100), AVSpeechUtteranceMaximumSpeechRate)
        XCTAssertEqual(Speech.utteranceRate(for: 1), AVSpeechUtteranceDefaultSpeechRate)
    }
}
