import Foundation

/// A route left for the app to pick up when it next comes to the front.
///
/// `OpenRecipeIntent` runs with `openAppWhenRun`, which launches or foregrounds the
/// app but hands it nothing: there is no URL and no activity. So the intent leaves
/// the `sharpedge://` URL here and `RootView` takes it when the scene becomes
/// active, through the same `Route.parse` path a widget tap uses.
///
/// Taking is destructive on purpose — a route that survived being consumed would
/// yank the cook back to that recipe every time they switched apps.
enum PendingRoute {
    static let key = "sharpedge.pendingRoute"

    static func write(_ route: Route, to defaults: UserDefaults = AppGroup.defaults) {
        defaults.set(route.url.absoluteString, forKey: key)
    }

    /// The waiting route, removed as it is read. Nil when there is none, or when what
    /// was left is not a route this build understands.
    static func take(from defaults: UserDefaults = AppGroup.defaults) -> Route? {
        guard let raw = defaults.string(forKey: key) else { return nil }
        defaults.removeObject(forKey: key)
        return URL(string: raw).flatMap(Route.parse)
    }
}
