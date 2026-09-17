import SwiftUI
import WidgetKit

/// What is planned for tonight, from the meal plan the app last showed. Tapping opens
/// the recipe; with nothing planned it opens the plan.
///
/// The widget process has no network and no notebook: everything it shows comes from
/// `WidgetSnapshot`, which the app rewrites whenever the plan changes. Lines are
/// filtered by date at render time so a snapshot written yesterday reads as nothing
/// planned rather than as yesterday's dinner.
struct TonightWidget: Widget {
    static let kind = "com.blanke.thesharpedge.tonight"

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: Self.kind, provider: TonightProvider()) { entry in
            TonightWidgetView(entry: entry)
                .containerBackground(for: .widget) { Theme.paper }
        }
        .configurationDisplayName("Tonight")
        .description("What's on the meal plan for today.")
        .supportedFamilies([.systemSmall, .systemMedium, .systemLarge,
                            .accessoryRectangular, .accessoryInline])
    }
}

struct TonightEntry: TimelineEntry {
    var date: Date
    /// Dinner if there is one, else the last meal planned today.
    var line: PlanLine?
    /// Every meal planned today, breakfast first.
    var today: [PlanLine]
}

struct TonightProvider: TimelineProvider {
    func placeholder(in context: Context) -> TonightEntry {
        let sample = PlanLine(slug: "goulash", title: "Goulash", meal: "dinner",
                              date: WidgetSnapshot.isoDay())
        return TonightEntry(date: Date(), line: sample, today: [sample])
    }

    func getSnapshot(in context: Context, completion: @escaping (TonightEntry) -> Void) {
        completion(context.isPreview ? placeholder(in: context) : current())
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<TonightEntry>) -> Void) {
        // The app reloads the timelines when the plan changes; midnight is the only
        // moment the same snapshot means something different.
        let midnight = Calendar.current.nextDate(after: Date(),
                                                 matching: DateComponents(hour: 0, minute: 0),
                                                 matchingPolicy: .nextTime)
            ?? Date().addingTimeInterval(3600)
        completion(Timeline(entries: [current()], policy: .after(midnight)))
    }

    private func current() -> TonightEntry {
        let today = WidgetSnapshot.isoDay()
        let order = ["breakfast", "lunch", "dinner"]
        let lines = (WidgetSnapshot.read()?.tonight ?? [])
            .filter { $0.date == today }
            .sorted { (order.firstIndex(of: $0.meal) ?? 9) < (order.firstIndex(of: $1.meal) ?? 9) }
        let tonight = lines.first { $0.meal == "dinner" } ?? lines.last
        return TonightEntry(date: Date(), line: tonight, today: lines)
    }
}

struct TonightWidgetView: View {
    @Environment(\.widgetFamily) private var family
    let entry: TonightEntry

    var body: some View {
        Group {
            switch family {
            case .accessoryInline:
                Text(entry.line.map { "Tonight: \($0.title)" } ?? "Nothing planned tonight")
            case .accessoryRectangular:
                VStack(alignment: .leading, spacing: 2) {
                    Text("TONIGHT").font(.caption2.weight(.semibold))
                    Text(entry.line?.title ?? "Nothing planned")
                        .font(.headline)
                        .lineLimit(2)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            default:
                card
            }
        }
        .widgetURL(entry.line.map { Route.recipeURL($0.slug) } ?? Route.plan.url)
    }

    private var card: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("TONIGHT")
                .font(.system(.caption2, design: .monospaced, weight: .semibold))
                .tracking(1.2)
                .foregroundStyle(Theme.accent)
            if let line = entry.line {
                Text(line.title)
                    .font(.system(.title3, design: .serif, weight: .semibold))
                    .foregroundStyle(Theme.ink)
                    .lineLimit(family == .systemSmall ? 3 : 2)
                    .minimumScaleFactor(0.8)
                if family != .systemSmall, entry.today.count > 1 {
                    ForEach(entry.today.filter { $0.meal != line.meal }, id: \.slug) { other in
                        Text("\(other.meal.capitalized) · \(other.title)")
                            .font(.footnote)
                            .foregroundStyle(Theme.faint)
                            .lineLimit(1)
                    }
                }
            } else {
                Text("Nothing planned tonight")
                    .font(.system(.body, design: .serif, weight: .semibold))
                    .foregroundStyle(Theme.ink)
                Text("Tap to open the plan")
                    .font(.footnote)
                    .foregroundStyle(Theme.faint)
            }
            Spacer(minLength: 0)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }
}
