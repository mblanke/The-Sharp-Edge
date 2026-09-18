import SwiftUI

/// The six motion verbs of `docs/design-language.md`, as animations.
///
/// The numbers live in `shared/design/motion.json`; a build cannot read that file, so
/// `Motion.verbs` mirrors it and `MotionParityTests` decodes the JSON and fails on any
/// difference — including a verb added on one side and not the other. Change the JSON
/// first, then this table.
///
/// **Nothing else animates.** A view that wants a seventh verb wants one of these.
///
/// Reduced motion is read from the system rather than plumbed through the environment,
/// so a verb is one expression at every call site. Each verb keeps its meaning when
/// motion is off: `ripple`'s ochre flash stays (it is information, not decoration) and
/// only the sweep and the digit roll go.
///
/// Lives in the shared module because the design language says these verbs are shared
/// by the app, the widget and the Live Activity — `TimerRing` draws `ring` and is
/// compiled into all three.
enum Motion {

    /// One verb's numbers, in the units `motion.json` uses: milliseconds and points.
    struct Verb {
        let durationMS: Double
        let easing: Easing
        /// How far something travels. 0 for a verb that does not move anything.
        let distancePX: Double
        /// Delay added per item in a list (`ripple` only).
        let staggerMS: Double
        let reducedDurationMS: Double
        let reducedDistancePX: Double
        let reducedStaggerMS: Double

        init(durationMS: Double, easing: Easing, distancePX: Double = 0, staggerMS: Double = 0,
                    reducedDurationMS: Double, reducedDistancePX: Double = 0, reducedStaggerMS: Double = 0) {
            self.durationMS = durationMS
            self.easing = easing
            self.distancePX = distancePX
            self.staggerMS = staggerMS
            self.reducedDurationMS = reducedDurationMS
            self.reducedDistancePX = reducedDistancePX
            self.reducedStaggerMS = reducedStaggerMS
        }

        var duration: TimeInterval { (reduceMotion ? reducedDurationMS : durationMS) / 1000 }
        var distance: CGFloat { CGFloat(reduceMotion ? reducedDistancePX : distancePX) }
        var stagger: TimeInterval { (reduceMotion ? reducedStaggerMS : staggerMS) / 1000 }

        /// The animation, with reduced motion already taken into account.
        var animation: Animation { easing.animation(duration: duration) }

        /// The same, delayed by this item's place in a list.
        func animation(index: Int) -> Animation {
            animation.delay(stagger * Double(max(0, index)))
        }
    }

    enum Easing: Equatable {
        case ease
        case easeOut
        case easeInOut
        case curve(Double, Double, Double, Double)

        func animation(duration: TimeInterval) -> Animation {
            guard duration > 0 else { return .linear(duration: 0) }
            switch self {
            case .ease: return .easeInOut(duration: duration)   // CSS `ease` is an ease-in-out curve
            case .easeOut: return .easeOut(duration: duration)
            case .easeInOut: return .easeInOut(duration: duration)
            case let .curve(a, b, c, d): return .timingCurve(a, b, c, d, duration: duration)
            }
        }

        /// How `motion.json` spells it — including the JSON's own number formatting,
        /// so the parity test compares strings and not a re-parsed approximation.
        var css: String {
            switch self {
            case .ease: return "ease"
            case .easeOut: return "ease-out"
            case .easeInOut: return "ease-in-out"
            case let .curve(a, b, c, d):
                let n = [a, b, c, d].map(Self.number).joined(separator: ", ")
                return "cubic-bezier(\(n))"
            }
        }

        /// `1` rather than `1.0`, which is how CSS and the JSON write a whole number.
        private static func number(_ value: Double) -> String {
            value == value.rounded() ? String(Int(value)) : String(value)
        }
    }

    /// Whether the cook has asked for less movement.
    static var reduceMotion: Bool {
        #if canImport(UIKit) && !os(watchOS)
        return UIAccessibility.isReduceMotionEnabled
        #else
        return false
        #endif
    }

    // MARK: - The six

    /// Content arriving: a fade and a small rise.
    static let settle = Verb(durationMS: 160, easing: .easeOut, distancePX: 6,
                                    reducedDurationMS: 0, reducedDistancePX: 0)

    /// A quantity that has just been rescaled: the ochre flash sweeps down the list.
    static let ripple = Verb(durationMS: 450, easing: .ease, staggerMS: 20,
                                    reducedDurationMS: 450, reducedStaggerMS: 0)

    /// The next or previous step in cook mode.
    static let advance = Verb(durationMS: 220, easing: .easeOut, distancePX: 24,
                                     reducedDurationMS: 120, reducedDistancePX: 0)

    /// A running timer: the arc's pulse when it reaches zero.
    static let ring = Verb(durationMS: 600, easing: .easeInOut, reducedDurationMS: 0)

    /// A sheet or a drawer.
    static let slide = Verb(durationMS: 260, easing: .curve(0.2, 0.8, 0.2, 1),
                                   reducedDurationMS: 0)

    /// Press or hover on anything pressable.
    static let lift = Verb(durationMS: 120, easing: .ease, distancePX: 2,
                                  reducedDurationMS: 0, reducedDistancePX: 0)

    /// Every verb by the name `motion.json` gives it. The parity test walks this.
    static let verbs: [String: Verb] = [
        "settle": settle, "ripple": ripple, "advance": advance,
        "ring": ring, "slide": slide, "lift": lift,
    ]

    // MARK: - Ready-made

    /// `settle` as a transition: fade in, rising into place.
    static var settleTransition: AnyTransition {
        guard settle.distance > 0 else { return .opacity }
        return .asymmetric(
            insertion: .opacity.combined(with: .offset(y: settle.distance)),
            removal: .opacity)
    }

    /// `ripple`'s delay for the row at `index`.
    static func ripple(index: Int) -> Animation { ripple.animation(index: index) }

    /// `advance` as a transition, sliding the way the cook swiped: +1 forward, -1 back.
    static func advanceTransition(direction: Int) -> AnyTransition {
        let d = advance.distance
        guard d > 0 else { return .opacity }
        let forward = direction >= 0
        return .asymmetric(
            insertion: .opacity.combined(with: .offset(x: forward ? d : -d)),
            removal: .opacity.combined(with: .offset(x: forward ? -d : d)))
    }

    /// `ring`'s one pulse when a timer reaches zero, and the ochre threshold it shares
    /// with `TimerRing.lastMinute`.
    static let ringWarnSeconds: TimeInterval = 60
    static let ringPulses = 1
    /// The arc itself follows the wall clock; with motion reduced it steps once a
    /// second instead of gliding.
    static var ringDrain: Animation { reduceMotion ? .linear(duration: 0) : .linear(duration: 1) }

    /// `lift`'s shadow — the same values as the CSS.
    static let liftShadow = (color: Color(.sRGB, red: 20/255, green: 22/255, blue: 28/255, opacity: 0.08),
                                    radius: 10.0 / 2, y: 3.0)
}

// MARK: - Modifiers

extension View {
    /// `lift`: a pressable surface rises a little under the finger or the pointer.
    /// With motion reduced nothing moves and the surface dims instead, so a press is
    /// still answered.
    func lift(_ pressed: Bool) -> some View {
        modifier(LiftModifier(pressed: pressed))
    }
}

struct LiftModifier: ViewModifier {
    let pressed: Bool

    func body(content: Content) -> some View {
        let reduced = Motion.reduceMotion
        return content
            .offset(y: pressed ? -Motion.lift.distance : 0)
            .shadow(color: pressed && !reduced ? Motion.liftShadow.color : .clear,
                    radius: Motion.liftShadow.radius, y: Motion.liftShadow.y)
            .opacity(reduced && pressed ? 0.75 : 1)
            .animation(Motion.lift.animation, value: pressed)
    }
}
