import SwiftUI

/// The companion watch app, as a foundation only. It compiles the shared module
/// (`Route`, `WidgetSnapshot`, `Theme`) so the types are proven portable, and shows
/// the app's name. A watch has its own App Group container, so nothing the iPad
/// writes reaches it yet — the shopping list and timers arrive with
/// WatchConnectivity in a later commit.
@main
struct TheSharpEdgeWatchApp: App {
    var body: some Scene {
        WindowGroup {
            WatchHomeView()
        }
    }
}

struct WatchHomeView: View {
    var body: some View {
        VStack(spacing: 8) {
            Text("The Sharp Edge")
                .font(.system(.title3, design: .serif, weight: .semibold))
                .foregroundStyle(Theme.ink)
                .multilineTextAlignment(.center)
            Text("Timers and the shopping list arrive here soon.")
                .font(.footnote)
                .foregroundStyle(Theme.faint)
                .multilineTextAlignment(.center)
        }
        .padding()
    }
}
