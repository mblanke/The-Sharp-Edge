import AVFoundation
import Foundation

/// The slice of `AVSpeechSynthesizer` that `Speech` drives, so a spy can stand in.
protocol SpeechSynthesizing: AnyObject {
    var isSpeaking: Bool { get }
    var delegate: AVSpeechSynthesizerDelegate? { get set }
    func speak(_ utterance: AVSpeechUtterance)
    @discardableResult
    func stopSpeaking(at boundary: AVSpeechBoundary) -> Bool
}

extension AVSpeechSynthesizer: SpeechSynthesizing {}

/// On-device speech output — the counterpart of `SpeechRecognizerService`, and the
/// same shape as `web/src/lib/speech.ts` so cook mode and the library's answers can
/// be read aloud on either client. Everything is synthesised by the OS; nothing is
/// sent anywhere.
///
/// `isEnabled` is the master switch ("Read steps aloud" in Settings): when it is off
/// `speak` is a no-op. `rate` is a multiplier over the voice's natural pace, stored
/// as the web app stores it, and mapped onto `AVSpeechUtterance`'s 0…1 scale here.
@MainActor
final class Speech: NSObject, ObservableObject {
    enum Keys {
        static let enabled = "sharpedge.speech.enabled"
        static let rate = "sharpedge.speech.rate"
    }

    static let rateRange: ClosedRange<Double> = 0.5...2.0
    static let shared = Speech()

    @Published private(set) var isSpeaking = false

    @Published var isEnabled: Bool {
        didSet {
            defaults.set(isEnabled, forKey: Keys.enabled)
            if !isEnabled { stop() }
        }
    }

    /// 1 is the voice's own pace. Clamped on the way in, so a stray value from an
    /// older build or a slider overshoot never produces a chipmunk.
    @Published var rate: Double {
        didSet {
            if !Self.rateRange.contains(rate) { rate = Self.clamp(rate) }
            defaults.set(rate, forKey: Keys.rate)
        }
    }

    private let synthesizer: SpeechSynthesizing
    private let defaults: UserDefaults
    private let configuresAudioSession: Bool
    /// The newest utterance. Only its end may clear `isSpeaking`: an interrupted one
    /// reports its cancellation after its replacement has already started.
    private var current: AVSpeechUtterance?
    private var ownsAudioSession = false

    init(synthesizer: SpeechSynthesizing = AVSpeechSynthesizer(),
         defaults: UserDefaults = .standard,
         configuresAudioSession: Bool = true) {
        self.synthesizer = synthesizer
        self.defaults = defaults
        self.configuresAudioSession = configuresAudioSession
        self.isEnabled = defaults.object(forKey: Keys.enabled) as? Bool ?? true
        self.rate = Self.clamp(defaults.object(forKey: Keys.rate) as? Double ?? 1)
        super.init()
        synthesizer.delegate = self
    }

    static func clamp(_ rate: Double) -> Double {
        guard rate.isFinite else { return 1 }
        return min(rateRange.upperBound, max(rateRange.lowerBound, rate))
    }

    /// `lang` is a lexicon code (`en`, `fr`, `de`, `ro`) or a BCP-47 tag.
    func speak(_ text: String, lang: String, interrupt: Bool = true) {
        let body = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard isEnabled, !body.isEmpty else { return }
        if interrupt { synthesizer.stopSpeaking(at: .immediate) }

        let utterance = AVSpeechUtterance(string: body)
        utterance.voice = preferredVoice(for: lang)
        utterance.rate = Self.utteranceRate(for: rate)

        activateAudioSession()
        current = utterance
        isSpeaking = true
        synthesizer.speak(utterance)
    }

    func stop() {
        synthesizer.stopSpeaking(at: .immediate)
        current = nil
        isSpeaking = false
        deactivateAudioSession()
    }

    /// `AVSpeechUtteranceDefaultSpeechRate` is the voice's natural pace; the stored
    /// multiplier scales it within the framework's bounds.
    static func utteranceRate(for multiplier: Double) -> Float {
        let scaled = AVSpeechUtteranceDefaultSpeechRate * Float(clamp(multiplier))
        return min(AVSpeechUtteranceMaximumSpeechRate, max(AVSpeechUtteranceMinimumSpeechRate, scaled))
    }

    /// The best installed voice for a language: premium over enhanced over compact,
    /// then the exact regional tag. Falls back to whatever the OS offers for the
    /// language, then to the device's own voice — a step read in the wrong accent
    /// beats a silent one.
    func preferredVoice(for lang: String) -> AVSpeechSynthesisVoice? {
        let tag = CaptureLanguage(rawValue: lang.lowercased())?.localeIdentifier ?? lang
        let base = tag.split(whereSeparator: { $0 == "-" || $0 == "_" }).first.map(String.init)?.lowercased()
            ?? tag.lowercased()

        let candidates = AVSpeechSynthesisVoice.speechVoices().filter { voice in
            let l = voice.language.lowercased().replacingOccurrences(of: "_", with: "-")
            return l == base || l.hasPrefix(base + "-")
        }
        func score(_ voice: AVSpeechSynthesisVoice) -> Int {
            var s = 0
            switch voice.quality {
            case .premium: s += 40
            case .enhanced: s += 20
            default: break
            }
            if voice.language.caseInsensitiveCompare(tag) == .orderedSame { s += 10 }
            return s
        }
        let best = candidates.reduce(nil as AVSpeechSynthesisVoice?) { best, voice in
            guard let best else { return voice }
            return score(voice) > score(best) ? voice : best
        }
        return best ?? AVSpeechSynthesisVoice(language: tag) ?? AVSpeechSynthesisVoice(language: nil)
    }

    // MARK: audio session

    /// Playback that ducks music rather than stopping it, active only while speaking.
    /// Cook mode's microphone may already hold the session for recording; in that
    /// case it is left alone (`.playAndRecord` plays), except that a record-only
    /// session is widened so the voice is actually audible.
    private func activateAudioSession() {
        guard configuresAudioSession else { return }
        let session = AVAudioSession.sharedInstance()
        do {
            switch session.category {
            case .playAndRecord:
                return
            case .record:
                try session.setCategory(.playAndRecord, mode: .default, options: [.duckOthers, .defaultToSpeaker])
                return
            default:
                try session.setCategory(.playback, mode: .default, options: [.duckOthers, .mixWithOthers])
                try session.setActive(true)
                ownsAudioSession = true
            }
        } catch {
            // no session — the synthesiser still speaks through whatever is active
        }
    }

    private func deactivateAudioSession() {
        guard ownsAudioSession else { return }
        ownsAudioSession = false
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }

    // MARK: delegate plumbing

    fileprivate func started(_ utterance: AVSpeechUtterance) {
        if utterance === current { isSpeaking = true }
    }

    fileprivate func ended(_ utterance: AVSpeechUtterance) {
        guard utterance === current else { return }
        current = nil
        isSpeaking = false
        deactivateAudioSession()
    }
}

extension Speech: AVSpeechSynthesizerDelegate {
    /// The synthesiser calls back on the main thread in practice, but that is not a
    /// contract; hop only when needed so tests driving the delegate see the change at once.
    private nonisolated func onMain(_ body: @escaping @MainActor () -> Void) {
        if Thread.isMainThread {
            MainActor.assumeIsolated(body)
        } else {
            Task { @MainActor in body() }
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didStart utterance: AVSpeechUtterance) {
        onMain { self.started(utterance) }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        onMain { self.ended(utterance) }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        onMain { self.ended(utterance) }
    }
}
