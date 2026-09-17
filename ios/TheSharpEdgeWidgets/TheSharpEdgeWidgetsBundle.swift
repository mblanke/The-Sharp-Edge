import SwiftUI
import WidgetKit

/// Every widget the app ships. The Live Activity for cook timers joins this bundle
/// once it exists; it reads the same `WidgetSnapshot` file the Tonight widget does.
@main
struct TheSharpEdgeWidgetsBundle: WidgetBundle {
    var body: some Widget {
        TonightWidget()
    }
}
