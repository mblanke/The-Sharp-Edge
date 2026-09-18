import ActivityKit
import AppIntents
import SwiftUI
import WidgetKit

/// A cook timer on the lock screen and in the Dynamic Island. The app owns the timer
/// (`TimerCenter`); this only draws the content state it is handed, so the banner
/// and the in-app countdown drain from the same `endAt`.
///
/// The iPad has no Dynamic Island, so the lock-screen banner is the primary surface:
/// it carries the same Pause and +1 min buttons the expanded island does. The island
/// is always black, so its regions are pinned to the dark palette.
struct CookTimerLiveActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: CookTimerAttributes.self) { context in
            TimerBanner(attributes: context.attributes, state: context.state)
                .activityBackgroundTint(Theme.card)
                .activitySystemActionForegroundColor(Theme.ink)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    TimerArc(attributes: context.attributes, state: context.state, lineWidth: 4)
                        .frame(width: 44, height: 44)
                        .padding(.leading, 4)
                        .environment(\.colorScheme, .dark)
                }
                DynamicIslandExpandedRegion(.center) {
                    TimerTitle(attributes: context.attributes, state: context.state)
                        .environment(\.colorScheme, .dark)
                }
                DynamicIslandExpandedRegion(.trailing) {
                    CountdownText(state: context.state, size: 24)
                        .padding(.trailing, 4)
                        .environment(\.colorScheme, .dark)
                }
                DynamicIslandExpandedRegion(.bottom) {
                    TimerButtons(attributes: context.attributes, state: context.state)
                        .padding(.top, 4)
                        .environment(\.colorScheme, .dark)
                }
            } compactLeading: {
                TimerGlyph(state: context.state, size: 13)
                    .environment(\.colorScheme, .dark)
            } compactTrailing: {
                CountdownText(state: context.state, size: 14)
                    .frame(maxWidth: 60)
                    .environment(\.colorScheme, .dark)
            } minimal: {
                TimerGlyph(state: context.state, size: 12)
                    .environment(\.colorScheme, .dark)
            }
            .widgetURL(Route.cookURL(context.attributes.slug, stepIndex: context.attributes.step))
            .keylineTint(Theme.primary)
        }
    }
}

// MARK: - Reading the state

/// What a content state means at the moment it is drawn.
struct TimerPhase {
    let running: Bool
    let done: Bool
    /// Seconds left now.
    let left: TimeInterval

    init(state: CookTimerAttributes.ContentState, at now: Date = Date()) {
        if let endAt = state.endAt {
            running = true
            left = max(0, endAt.timeIntervalSince(now))
        } else {
            running = false
            left = state.left
        }
        done = state.fired || left <= 0
    }

    /// Ochre inside the last minute and once done — the `ring` verb's rule.
    var urgent: Bool { TimerRing.isUrgent(remaining: left, done: done) }
    var color: Color { urgent ? Theme.accent : Theme.primary }
}

// MARK: - Pieces

/// The lock-screen banner: a tile-blue edge, the ring, the recipe and its step, the
/// buttons, and the countdown.
struct TimerBanner: View {
    let attributes: CookTimerAttributes
    let state: CookTimerAttributes.ContentState

    var body: some View {
        HStack(spacing: 12) {
            // The Faïence edge. The tile motif itself lands with the design gallery.
            RoundedRectangle(cornerRadius: 3, style: .continuous)
                .fill(TimerPhase(state: state).color)
                .frame(width: 5)
            TimerArc(attributes: attributes, state: state, lineWidth: 4)
                .frame(width: 44, height: 44)
            VStack(alignment: .leading, spacing: 8) {
                TimerTitle(attributes: attributes, state: state)
                TimerButtons(attributes: attributes, state: state)
            }
            Spacer(minLength: 8)
            CountdownText(state: state, size: 30)
        }
        .padding(.vertical, 12)
        .padding(.horizontal, 14)
    }
}

/// The recipe title in Fraunces and "STEP 3 OF 7" as a mono label.
struct TimerTitle: View {
    let attributes: CookTimerAttributes
    let state: CookTimerAttributes.ContentState

    private var stepLine: String {
        let n = attributes.step + 1
        return attributes.stepCount > 0 ? "step \(n) of \(attributes.stepCount)" : "step \(n)"
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(attributes.title)
                .font(Typography.display(17))
                .foregroundStyle(Theme.ink)
                .lineLimit(1)
            Text(stepLine.uppercased())
                .font(Typography.mono(11, weight: .semibold))
                .tracking(1.2)
                .foregroundStyle(TimerPhase(state: state).urgent ? Theme.accent : Theme.faint)
                .lineLimit(1)
        }
    }
}

/// The countdown. A running timer's text ticks on its own; a paused one is a number;
/// a finished one says so.
struct CountdownText: View {
    let state: CookTimerAttributes.ContentState
    let size: CGFloat

    var body: some View {
        let phase = TimerPhase(state: state)
        Group {
            if phase.done {
                Text("done")
            } else if let endAt = state.endAt {
                Text(timerInterval: min(Date(), endAt)...endAt, countsDown: true)
                    .multilineTextAlignment(.trailing)
            } else {
                Text(TimerFormat.countdown(state.left))
            }
        }
        .font(Typography.mono(size, weight: .semibold))
        .monospacedDigit()
        .foregroundStyle(phase.urgent ? Theme.accent : Theme.inkAccent)
        .lineLimit(1)
        .minimumScaleFactor(0.6)
    }
}

/// The `ring` verb. A running timer drains on the wall clock through the system's
/// timer-interval progress, which is the only arc that moves without an update; a
/// paused or finished one is the app's own `TimerRing`, frozen where it stands.
struct TimerArc: View {
    let attributes: CookTimerAttributes
    let state: CookTimerAttributes.ContentState
    var lineWidth: CGFloat = 4

    var body: some View {
        let phase = TimerPhase(state: state)
        if phase.running, !phase.done, let endAt = state.endAt {
            let span = max(1, attributes.total)
            ProgressView(timerInterval: endAt.addingTimeInterval(-span)...endAt, countsDown: true,
                         label: { EmptyView() }, currentValueLabel: { EmptyView() })
                .progressViewStyle(.circular)
                .tint(phase.color)
        } else {
            TimerRing(remaining: phase.left, total: max(1, attributes.total), done: phase.done, lineWidth: lineWidth)
        }
    }
}

/// The small timer mark for the compact and minimal island.
struct TimerGlyph: View {
    let state: CookTimerAttributes.ContentState
    let size: CGFloat

    var body: some View {
        Image(systemName: TimerPhase(state: state).done ? "checkmark.circle.fill" : "timer")
            .font(Typography.symbol(size, weight: .semibold))
            .foregroundStyle(TimerPhase(state: state).color)
    }
}

/// Pause / Resume and +1 min. `LiveActivityIntent`s, performed by the app.
struct TimerButtons: View {
    let attributes: CookTimerAttributes
    let state: CookTimerAttributes.ContentState

    var body: some View {
        let phase = TimerPhase(state: state)
        HStack(spacing: 8) {
            if !phase.done {
                Button(intent: PauseTimerIntent(timerId: attributes.timerId)) {
                    Label(phase.running ? "Pause" : "Resume",
                          systemImage: phase.running ? "pause.fill" : "play.fill")
                }
                .buttonStyle(ActivityButtonStyle(filled: true))
            }
            Button(intent: ExtendTimerIntent(timerId: attributes.timerId, minutes: 1)) {
                Label("+1 min", systemImage: "plus")
            }
            .buttonStyle(ActivityButtonStyle(filled: false))
        }
    }
}

/// The app's primary and secondary buttons, at banner height. Filled is tile blue
/// with off-white text; outlined is card with a line and blue text.
struct ActivityButtonStyle: ButtonStyle {
    var filled: Bool

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(Typography.mono(13, weight: .semibold))
            .labelStyle(.titleAndIcon)
            .foregroundStyle(filled ? Theme.offWhite : Theme.inkAccent)
            .padding(.horizontal, 12)
            .frame(minHeight: 34)
            .background(filled ? Theme.primaryDeep : Theme.card, in: Capsule())
            .overlay(Capsule().stroke(filled ? Color.clear : Theme.line, lineWidth: 1))
            .opacity(configuration.isPressed ? 0.7 : 1)
            .contentShape(Capsule())
    }
}
