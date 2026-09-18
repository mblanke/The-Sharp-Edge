import Foundation

#if canImport(ActivityKit)
import ActivityKit

/// The timer store's window onto the lock screen. One `Activity` per timer id; the
/// content state is the same wall-clock triple `CookTimer` keeps, so the banner and
/// the in-app countdown drain from the same `endAt`.
///
/// Every ActivityKit call is best-effort. A refused request (activities switched off
/// in Settings, too many already up) is not something the cook can act on from a
/// pot, so it is swallowed and the in-app timer carries on alone.
@MainActor
final class LiveActivityBridge: TimerActivityBridge {
    private var activities: [String: Activity<CookTimerAttributes>] = [:]

    /// How long a finished timer stays on the lock screen saying "done".
    static let doneLinger: TimeInterval = 5 * 60

    init() {
        // Activities outlive the process: after a relaunch, adopt the ones still up
        // so a pause from the tray reaches the banner the last run put there.
        for activity in Activity<CookTimerAttributes>.activities {
            activities[activity.attributes.timerId] = activity
        }
    }

    static func attributes(for timer: CookTimer) -> CookTimerAttributes {
        CookTimerAttributes(timerId: timer.id, slug: timer.slug, title: timer.title,
                            step: timer.step, stepCount: timer.stepCount, total: timer.total)
    }

    static func state(for timer: CookTimer, at now: Date = Date()) -> CookTimerAttributes.ContentState {
        CookTimerAttributes.ContentState(endAt: timer.endAt, left: timer.remaining(at: now), fired: timer.fired)
    }

    func start(_ timer: CookTimer) {
        guard ActivityAuthorizationInfo().areActivitiesEnabled else { return }
        if activities[timer.id] != nil {
            update(timer)
            return
        }
        let content = ActivityContent(state: Self.state(for: timer), staleDate: nil)
        activities[timer.id] = try? Activity.request(attributes: Self.attributes(for: timer),
                                                     content: content, pushType: nil)
    }

    func update(_ timer: CookTimer) {
        guard let activity = activities[timer.id] else { return }
        let content = ActivityContent(state: Self.state(for: timer), staleDate: nil)
        Task { await activity.update(content) }
    }

    func end(_ timer: CookTimer, fired: Bool) {
        guard let activity = activities.removeValue(forKey: timer.id) else { return }
        var state = Self.state(for: timer)
        state.fired = fired
        let content = ActivityContent(state: state, staleDate: nil)
        let policy: ActivityUIDismissalPolicy = fired
            ? .after(Date().addingTimeInterval(Self.doneLinger))
            : .immediate
        Task { await activity.end(content, dismissalPolicy: policy) }
    }
}
#endif
