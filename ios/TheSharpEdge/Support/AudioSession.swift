import AVFoundation

/// The one owner of `AVAudioSession`, because there were three.
///
/// `Speech` negotiated politely — it read the current category and widened a record-only
/// session rather than stealing it. `SpeechRecognizerService` did not: it set `.record`
/// unconditionally on start and, worse, called `setActive(false)` on stop with no
/// ownership check, so ending dictation killed an utterance that was still being spoken.
/// `CookModeView` then patched the category back to `.playAndRecord` from the view layer,
/// inside the same `Task` that started the recogniser — a workaround for the second owner,
/// racing it.
///
/// Three writers to one piece of global state, each correct on its own. So: claims, not
/// categories. A feature says what it is doing, this decides what the session should be,
/// and the session is only deactivated when the last claim is released.
@MainActor
enum KitchenAudioSession {

    enum Claim: Hashable {
        /// Reading a step aloud, or an Ask answer.
        case speaking
        /// A recogniser holding the microphone: dictation, or cook mode's voice control.
        case listening
    }

    /// Test seam. The simulator has no audio hardware worth configuring and the unit
    /// tests drive the delegates directly; `Speech(configuresAudioSession: false)`
    /// used to carry this alone.
    static var isEnabled = true

    private(set) static var claims: Set<Claim> = []

    /// Take a claim and set the session to suit everything currently claimed.
    /// Idempotent: claiming twice is one claim, which is what makes it safe to call
    /// from `speak()` on every utterance.
    static func claim(_ claim: Claim) {
        guard isEnabled else { claims.insert(claim); return }
        claims.insert(claim)
        apply()
    }

    /// Give a claim back. The session goes inactive only when nothing else holds it —
    /// this is the line whose absence let dictation cut off a spoken step.
    static func release(_ claim: Claim) {
        guard isEnabled else { claims.remove(claim); return }
        guard claims.remove(claim) != nil else { return }
        apply()
    }

    private static func apply() {
        let session = AVAudioSession.sharedInstance()
        do {
            switch (claims.contains(.speaking), claims.contains(.listening)) {
            case (true, true):
                // Both at once — cook mode's voice control, where a command is heard and
                // the next step is read back. `.playAndRecord` plays as well as records;
                // `.defaultToSpeaker` because the iPad is across the counter, not at an ear.
                try session.setCategory(.playAndRecord, mode: .default,
                                        options: [.duckOthers, .defaultToSpeaker])
                try session.setActive(true)
            case (false, true):
                // Listening alone keeps `.measurement`, which turns off the system signal
                // processing Apple asks you to turn off for speech recognition. Folding
                // this into the case above would quietly cost dictation accuracy to fix a
                // conflict dictation alone does not have.
                try session.setCategory(.record, mode: .measurement, options: .duckOthers)
                try session.setActive(true)
            case (true, false):
                // Duck the music, do not stop it.
                try session.setCategory(.playback, mode: .default,
                                        options: [.duckOthers, .mixWithOthers])
                try session.setActive(true)
            case (false, false):
                try session.setActive(false, options: .notifyOthersOnDeactivation)
            }
        } catch {
            // A session that will not configure is not something a cook can act on from
            // a pot. The synthesiser still speaks and the recogniser still hears through
            // whatever is active; both are best-effort by design.
        }
    }

    /// Test helper — drops every claim without touching the hardware.
    static func resetForTesting() { claims.removeAll() }
}
