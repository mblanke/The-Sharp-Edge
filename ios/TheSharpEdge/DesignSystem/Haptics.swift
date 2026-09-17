import SwiftUI
import UIKit

/// The app's haptic vocabulary: five verbs, so a screen never invents a sixth.
///
/// Generators are UIKit main-thread objects; a call from anywhere else hops to
/// main rather than trapping. Feedback that follows a *value* (the stepper's count,
/// a ticked line, a timer reaching zero) uses the `.haptic(_:trigger:)` modifier,
/// which speaks the same vocabulary through `sensoryFeedback`.
enum Haptics {
    enum Kind { case tap, select, success, warning, done }

    /// A button did something small.
    static func tap() { fire(.tap) }
    /// A value moved under the finger.
    static func select() { fire(.select) }
    /// Saved, sent, connected.
    static func success() { fire(.success) }
    /// Refused, failed, needs a look.
    static func warning() { fire(.warning) }
    /// A timer finished: the buzz that goes with the chime.
    static func done() { fire(.done) }

    static func fire(_ kind: Kind) {
        onMain {
            switch kind {
            case .tap:
                UIImpactFeedbackGenerator(style: .light).impactOccurred()
            case .select:
                UISelectionFeedbackGenerator().selectionChanged()
            case .success:
                UINotificationFeedbackGenerator().notificationOccurred(.success)
            case .warning:
                UINotificationFeedbackGenerator().notificationOccurred(.warning)
            case .done:
                UIImpactFeedbackGenerator(style: .heavy).impactOccurred()
                UINotificationFeedbackGenerator().notificationOccurred(.success)
            }
        }
    }

    private static func onMain(_ work: @escaping () -> Void) {
        if Thread.isMainThread { work() } else { DispatchQueue.main.async(execute: work) }
    }
}

extension Haptics.Kind {
    /// The same verb for `sensoryFeedback`.
    var sensory: SensoryFeedback {
        switch self {
        case .tap: return .impact(weight: .light)
        case .select: return .selection
        case .success: return .success
        case .warning: return .warning
        case .done: return .impact(weight: .heavy)
        }
    }
}

extension View {
    /// Haptics that follow a value rather than an action.
    func haptic<T: Equatable>(_ kind: Haptics.Kind, trigger: T) -> some View {
        sensoryFeedback(kind.sensory, trigger: trigger)
    }

    /// The same, firing only for the transitions `when` accepts (old, new) —
    /// a timer reaching zero, not a timer being reset.
    func haptic<T: Equatable>(_ kind: Haptics.Kind, trigger: T,
                              when condition: @escaping (T, T) -> Bool) -> some View {
        sensoryFeedback(kind.sensory, trigger: trigger, condition: condition)
    }
}
