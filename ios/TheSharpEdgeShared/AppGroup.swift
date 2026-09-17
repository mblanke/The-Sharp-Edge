import Foundation

/// The App Group shared by the app, its widgets and (later) its Live Activity.
/// Everything the widget can show has to cross this boundary as a file or a
/// UserDefaults key, so this is the one place the identifier is spelled.
enum AppGroup {
    static let id = "group.com.blanke.thesharpedge"

    /// The group suite. Falls back to `.standard` when the suite cannot be created
    /// (an unsigned test run, a build without the entitlement) so callers never
    /// have to unwrap; in that case nothing is shared, but nothing is lost either.
    static let defaults: UserDefaults = UserDefaults(suiteName: id) ?? .standard

    /// The shared container, or nil where the process is not entitled to it.
    static var containerURL: URL? {
        FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: id)
    }
}
