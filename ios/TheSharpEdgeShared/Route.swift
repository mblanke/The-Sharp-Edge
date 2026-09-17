import Foundation

/// Deep links into the app on the `sharpedge://` scheme. Widgets, the Live Activity,
/// Shortcuts and the printed cards' web URLs all end up here, so the grammar is small
/// and fixed:
///
///     sharpedge://r/<slug>                 the recipe
///     sharpedge://cook/<slug>?step=N       cook mode, N 1-based like the web tray
///     sharpedge://plan                     the meal plan
///     sharpedge://shopping                 the shopping list
///     sharpedge://pantry                   (reserved; the app shows the shopping list)
///
/// `step` is the number a cook reads on screen ("Step 3"), not the 0-based index the
/// timer store keeps; `cookURL(_:stepIndex:)` does the +1 so nobody hand-rolls it.
enum Route: Equatable {
    case recipe(String)
    case cook(String, step: Int?)
    case plan
    case shopping
    case pantry

    static let scheme = "sharpedge"

    static func parse(_ url: URL) -> Route? {
        guard let parts = URLComponents(url: url, resolvingAgainstBaseURL: false),
              parts.scheme?.lowercased() == scheme,
              let host = parts.host?.lowercased() else { return nil }
        let slug = parts.path.split(separator: "/").first.map(String.init) ?? ""
        switch host {
        case "r":
            guard !slug.isEmpty else { return nil }
            return .recipe(slug)
        case "cook":
            guard !slug.isEmpty else { return nil }
            let step = parts.queryItems?.first { $0.name == "step" }?.value.flatMap(Int.init)
            return .cook(slug, step: step.flatMap { $0 >= 1 ? $0 : nil })
        case "plan": return .plan
        case "shopping": return .shopping
        case "pantry": return .pantry
        default: return nil
        }
    }

    var url: URL {
        var parts = URLComponents()
        parts.scheme = Route.scheme
        switch self {
        case let .recipe(slug):
            parts.host = "r"
            parts.path = "/" + slug
        case let .cook(slug, step):
            parts.host = "cook"
            parts.path = "/" + slug
            if let step { parts.queryItems = [URLQueryItem(name: "step", value: String(step))] }
        case .plan: parts.host = "plan"
        case .shopping: parts.host = "shopping"
        case .pantry: parts.host = "pantry"
        }
        // Slugs are [a-z0-9-] (CLAUDE.md §11), so this cannot fail for real data; the
        // fallback keeps the accessor non-optional for the widget's `widgetURL`.
        return parts.url ?? URL(string: "\(Route.scheme)://plan")!
    }

    static func recipeURL(_ slug: String) -> URL { Route.recipe(slug).url }

    /// `stepIndex` is the 0-based index cook mode and `CookTimer` use.
    static func cookURL(_ slug: String, stepIndex: Int?) -> URL {
        Route.cook(slug, step: stepIndex.map { $0 + 1 }).url
    }
}
