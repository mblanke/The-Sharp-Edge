import SwiftUI
import WidgetKit

/// Every widget the app ships: the Tonight widget reads `WidgetSnapshot`; the cook
/// timer Live Activity is driven by the app through ActivityKit.
@main
struct TheSharpEdgeWidgetsBundle: WidgetBundle {
    var body: some Widget {
        TonightWidget()
        CookTimerLiveActivity()
    }
}
