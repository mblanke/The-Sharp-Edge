import SwiftUI

/// A ring that drains as a timer runs: tile blue, ochre inside the last minute, and
/// one pulse when it reaches zero. Depends on `Theme` alone (which is in the shared
/// module), so the Live Activity can draw the same ring by moving this file.
struct TimerRing: View {
    /// Seconds left.
    var remaining: TimeInterval
    /// The timer's full length.
    var total: TimeInterval
    var done: Bool
    var lineWidth: CGFloat = 3

    @State private var pulse = false

    /// Inside this many seconds the ring turns ochre — the `ring` verb's own
    /// threshold, so the design language and the drawing cannot drift.
    static let lastMinute: TimeInterval = Motion.ringWarnSeconds

    static func isUrgent(remaining: TimeInterval, done: Bool) -> Bool {
        done || remaining <= lastMinute
    }

    /// 1 when untouched, 0 when done.
    static func fraction(remaining: TimeInterval, total: TimeInterval) -> Double {
        guard total > 0 else { return 0 }
        return min(1, max(0, remaining / total))
    }

    private var fraction: Double { Self.fraction(remaining: remaining, total: total) }
    private var color: Color { Self.isUrgent(remaining: remaining, done: done) ? Theme.accent : Theme.primary }

    var body: some View {
        ZStack {
            Circle()
                .stroke(Theme.line, lineWidth: lineWidth)
            Circle()
                .trim(from: 0, to: fraction)
                .stroke(color, style: StrokeStyle(lineWidth: lineWidth, lineCap: .round))
                .rotationEffect(.degrees(-90))
                .animation(Motion.ringDrain, value: fraction)
                .animation(Motion.ring.animation, value: color)
        }
        .scaleEffect(pulse ? 1.15 : 1)
        // One pulse at zero, out and back inside the verb's 600 ms.
        .onChange(of: done) { _, isDone in
            guard isDone, !Motion.reduceMotion else { return }
            let half = Motion.ring.duration / 2
            withAnimation(.easeOut(duration: half)) { pulse = true }
            DispatchQueue.main.asyncAfter(deadline: .now() + half) {
                withAnimation(.easeIn(duration: half)) { pulse = false }
            }
        }
        .accessibilityHidden(true)
    }
}
