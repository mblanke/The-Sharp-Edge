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

    /// Inside this many seconds the ring turns ochre.
    static let lastMinute: TimeInterval = 60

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
                .animation(.linear(duration: 1), value: fraction)
                .animation(.easeOut(duration: 0.3), value: color)
        }
        .scaleEffect(pulse ? 1.15 : 1)
        .onChange(of: done) { _, isDone in
            guard isDone else { return }
            withAnimation(.easeOut(duration: 0.15)) { pulse = true }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) {
                withAnimation(.easeIn(duration: 0.3)) { pulse = false }
            }
        }
        .accessibilityHidden(true)
    }
}
