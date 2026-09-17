import Foundation

/// Which ingredients a step is about, for cook mode's side pane on an iPad.
///
/// A heuristic over words, not a data model: recipes do not map ingredients to
/// steps, and asking a cook to maintain that mapping is worse than a good guess
/// that is always shown next to the full list.
enum StepIngredients {
    /// Rows whose name, or its first meaningful word, appears in the step text.
    /// Order is the recipe's own.
    static func mentioned(in step: String, rows: [ScaledRow]) -> [ScaledRow] {
        let text = fold(step)
        guard !text.isEmpty else { return [] }
        return rows.filter { row in
            let name = fold(row.name)
            guard !name.isEmpty else { return false }
            if text.contains(name) { return true }
            // "chicken thighs, boned" → "chicken". Short and descriptive words do not
            // count, or "large" would match every step that says "largely".
            let words = name.split(whereSeparator: { !$0.isLetter }).map(String.init)
            guard let head = words.first(where: { $0.count >= 4 && !descriptors.contains($0) })
            else { return false }
            return text.contains(head)
        }
    }

    private static let descriptors: Set<String> = [
        "fresh", "large", "small", "medium", "chopped", "ground", "whole", "dried",
        "finely", "thinly", "sliced", "diced", "minced", "extra", "virgin", "grated",
        "roughly", "peeled", "boneless", "skinless", "unsalted", "plain",
    ]

    private static func fold(_ s: String) -> String {
        s.folding(options: [.diacriticInsensitive, .caseInsensitive], locale: nil).lowercased()
    }
}
