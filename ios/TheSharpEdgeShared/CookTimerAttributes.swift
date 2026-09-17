import Foundation

#if canImport(ActivityKit)
import ActivityKit

/// The Live Activity for a cook timer. Static attributes name the step; the content
/// state is the same wall-clock triple `CookTimer` keeps, so the activity and the
/// in-app countdown can never disagree about when the oven is done.
struct CookTimerAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        /// Set while running; nil while paused.
        var endAt: Date?
        var left: TimeInterval
        var fired: Bool
    }

    var timerId: String
    var slug: String
    var title: String
    /// 0-based step index.
    var step: Int
    var stepCount: Int
    var total: TimeInterval
}
#endif
