import SwiftUI

@main
struct TheSharpEdgeApp: App {
    @StateObject private var env = AppEnvironment()
    /// Cook timers outlive the screen that started them (a braise does not care which
    /// step you are looking at), so they are owned here and read everywhere. The one
    /// shared instance, because with Stage Manager there can be several windows.
    @StateObject private var timers = TimerCenter.shared

    init() {
        FontRegistrar.registerIfPresent()
        // The lock screen's Pause and +1 min buttons are performed in this process.
        TimerCenter.installIntentActions()
    }

    var body: some Scene {
        // The value is the recipe slug a second window opens on (`openWindow(value:)`
        // from a sidebar row) so Stage Manager and Split View can show two recipes
        // side by side. The first window launches with nil and restores itself.
        WindowGroup(for: String.self) { $slug in
            RootView(launchSlug: slug)
                .environmentObject(env)
                .environmentObject(env.offline)
                .environmentObject(env.config)
                .environmentObject(timers)
                .tint(Theme.primary)
        }
    }
}
