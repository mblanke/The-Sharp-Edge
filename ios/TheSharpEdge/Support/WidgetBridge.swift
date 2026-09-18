import Foundation
#if canImport(WidgetKit)
import WidgetKit
#endif

/// The app's side of the widget contract: it turns app types into `WidgetSnapshot`
/// lines and asks WidgetKit to redraw, and nothing else in the app needs to know
/// there is a file. Each publisher touches only its own field, so the plan does not
/// erase the timers and vice versa.
enum WidgetBridge {
    /// Where the snapshot goes. Tests point this at a scratch file so a unit test
    /// never rewrites the widget on the simulator that is also running the app.
    static var snapshotURL: URL? = WidgetSnapshot.url

    /// Replaces the loaded week's lines and keeps the rest: browsing to next week
    /// must not blank tonight, and days already gone are dropped so the file does
    /// not grow. ISO dates compare as strings.
    static func publish(plan: WeekPlan) {
        let days = Set(PlanWeek.days(of: plan.week))
        let today = WidgetSnapshot.isoDay()
        let lines = plan.entries.map {
            PlanLine(slug: $0.recipeSlug, title: $0.recipeTitle, meal: $0.meal, date: $0.date)
        }
        let changed = WidgetSnapshot.update(at: snapshotURL) { snap in
            snap.tonight = (snap.tonight.filter { !days.contains($0.date) } + lines)
                .filter { $0.date >= today }
                .sorted { $0.date < $1.date }
        }
        if changed { reload() }
    }

    static func publish(timers: [CookTimer], at now: Date, to url: URL? = WidgetBridge.snapshotURL) {
        let lines = timers.filter { !$0.isIdle(at: now) }.map {
            TimerLine(id: $0.id, slug: $0.slug, title: $0.title, step: $0.step,
                      endAt: $0.endAt, left: $0.remaining(at: now), total: $0.span)
        }
        if WidgetSnapshot.update(at: url, { $0.timers = lines }) { reload() }
    }

    static func publish(mode: AppMode) {
        if WidgetSnapshot.update(at: snapshotURL, { $0.mode = mode.rawValue }) { reload() }
    }

    static func reload() {
        #if canImport(WidgetKit)
        WidgetCenter.shared.reloadAllTimelines()
        #endif
    }
}
