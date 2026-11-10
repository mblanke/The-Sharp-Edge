import Foundation

/// Pasted or printed recipe text → a draft. A literal port of
/// `api/app/services/passage_import.parse_passage`, pinned case for case by
/// `shared/fixtures/passage_import.parse_passage.json` (CLAUDE.md §14).
///
/// Lines are classified (title, yield, ingredient, section, step, note) and each
/// ingredient row comes from `IngredientParse`, so structure is tested code and nothing
/// paraphrases what the cook pasted. No model is involved: this is the whole answer in a
/// device-hosted notebook, and the first answer everywhere else.
enum PassageParse {

    /// The server reads no more than this (`passage_import.MAX_CHARS`).
    static let maxCharacters = 20_000

    // MARK: - Patterns (same order and wording as the Python module)

    /// "5 lb/2.27 kg": keep the first reading. The letter guard keeps "1/2 cup" intact.
    private static let metricTwin = Regex(
        #"(?<=[A-Za-z])\s*/\s*\d[\d.,]*\s*(?:kg|g|mg|ml|l|litres?|liters?|fl\s?oz|oz|lb)s?\b\.?"#)
    private static let yieldLine = Regex(#"^(?:makes|serves|yield[s]?[:\s])\s*(.+)$"#)
    private static let yieldCount = Regex(#"(\d+)\s*([A-Za-zÀ-ÿ]+)?"#, caseInsensitive: false)
    private static let stepNumber = Regex(#"^\s*(?:\d+[.)]|step\s+\d+[:.]?)\s*"#)
    private static let noteLine = Regex(#"^\s*notes?\s*[:.]"#)
    /// "FOR THE BROTH:" / "GARNISH": a section header inside the ingredient list.
    private static let sectionLine = Regex(
        #"^(?:for\s+the\s+)?[A-ZÀ-Þ][A-ZÀ-Þ\s'’-]{2,30}:?$"#, caseInsensitive: false)
    private static let sentence = Regex(#"[.!?](?:\s|$)"#, caseInsensitive: false)
    /// "Salt, as needed": amount 0, an em dash that never scales (CLAUDE.md §5).
    private static let toTaste = Regex(#",?\s*(?:as needed|to taste)\s*$"#)
    /// List markers. A hyphen only counts with a space after it, so "-5°C" survives.
    private static let bullet = Regex(#"^\s*(?:[•·▪◦‣*]|[-–—]\s)\s*"#, caseInsensitive: false)
    /// "INGREDIENTS", "Method:", "NOTES" name the block that follows.
    private static let blockHeader = Regex(
        #"^(?:(ingredients?)|(steps?|method|directions?|instructions?|preparation)|(notes?|tips?))\s*:?$"#)
    /// "… until wilted. (15 minutes)": the step's own time, written after it.
    private static let trailingTime = Regex(
        #"\s*\(\s*(?:about\s+|approx\.?\s+)?(\d+\s*(?:hours?|hrs?|h|minutes?|mins?|seconds?|secs?))\s*\)\s*$"#)
    /// `photo_import._DURATION`: the first explicit duration in a step.
    private static let duration = Regex(
        #"(\d+)\s*(hours?|hrs?|heures?|stunden?|ore\b|h\b|"#
        + #"minutes?|minuten?|mins?|min\b|minute\b|"#
        + #"seconds?|secondes?|sekunden?|secs?|sec\b)"#)

    private enum Block { case ingredients, steps, notes }

    // MARK: - Helpers

    /// Python's `" ".join(line.split())`, then bullets and metric twins removed.
    private static func clean(_ line: String) -> String {
        let collapsed = line.components(separatedBy: .whitespacesAndNewlines)
            .filter { !$0.isEmpty }
            .joined(separator: " ")
        return metricTwin.replacingAll(in: bullet.replacingFirst(in: collapsed, with: ""), with: "")
            .trimmingCharacters(in: .whitespacesAndNewlines)
    }

    /// Python's `len()`: code points, not grapheme clusters.
    private static func length(_ text: String) -> Int { text.unicodeScalars.count }

    /// `photo_import._timer_seconds`.
    static func timerSeconds(_ text: String) -> Int? {
        guard let m = duration.firstMatch(in: text),
              let digits = m.groups[1], let value = Int(digits),
              let unit = m.groups[2]?.lowercased() else { return nil }
        if ["hour", "hr", "heure", "stunde", "ore", "h"].contains(where: unit.hasPrefix) {
            return value * 3600
        }
        if unit.hasPrefix("min") { return value * 60 }
        return value
    }

    /// A step and its timer. A bracketed time at the end is lifted out of the text.
    private static func step(_ text: String) -> Step {
        if let m = trailingTime.firstMatch(in: text) {
            let body = String(text[..<m.range.lowerBound]).trimmedTrailingWhitespace()
            return Step(text: body, timerSeconds: m.groups[1].flatMap(timerSeconds))
        }
        return Step(text: text, timerSeconds: timerSeconds(text))
    }

    /// A short line the shared parser can read a quantity or unit out of.
    private static func isIngredient(_ line: String) -> Bool {
        if length(line) > 110 || sentence.firstMatch(in: line) != nil { return false }
        if toTaste.firstMatch(in: line) != nil { return true }
        let row = IngredientParse.parse(line, lang: "en")
        return row.amount != 0 || !row.unit.isEmpty
    }

    /// Python's `str.title()`: a cased letter is upper after anything that is not one,
    /// lower otherwise. So "CHEF'S" is "Chef'S", as on the server.
    static func titleCased(_ text: String) -> String {
        var out = ""
        var previousIsCased = false
        for character in text {
            let cased = character.isUppercase || character.isLowercase
            if cased {
                out += previousIsCased ? character.lowercased() : character.uppercased()
            } else {
                out.append(character)
            }
            previousIsCased = cased
        }
        return out
    }

    // MARK: - Parse

    /// Deterministic pass: classify lines, structure with the shared parser.
    static func parse(_ text: String, fallbackTitle: String = "") -> PhotoDraft {
        let lines = text.components(separatedBy: .newlines).map(clean).filter { !$0.isEmpty }

        var title = ""
        var meta = ""
        var baseYield = 1
        var yieldWord = "servings"
        var ingredients: [Ingredient] = []
        var steps: [String] = []
        var notes: [String] = []
        var section: String?
        var seenIngredients = false
        var block: Block?

        for line in lines {
            if let h = blockHeader.firstMatch(in: line) {
                block = h.groups[1] != nil ? .ingredients : h.groups[2] != nil ? .steps : .notes
                continue
            }
            if block == .notes {
                notes.append(line)
                continue
            }
            if block == .steps {
                steps.append(stepNumber.replacingFirst(in: line, with: ""))
                continue
            }
            if meta.isEmpty, let m = yieldLine.firstMatch(in: line) {
                meta = line
                if let c = yieldCount.firstMatch(in: m.groups[1] ?? "") {
                    baseYield = max(1, c.groups[1].flatMap { Int($0) } ?? 1)
                    let word = (c.groups[2] ?? "servings").trimmingCharacters(in: .whitespacesAndNewlines)
                    yieldWord = word.isEmpty ? "servings" : word
                }
                continue
            }
            if noteLine.firstMatch(in: line) != nil {
                notes.append(noteLine.replacingFirst(in: line, with: "")
                    .trimmingCharacters(in: .whitespacesAndNewlines))
                continue
            }
            if isIngredient(line) {
                var row: Ingredient
                if toTaste.firstMatch(in: line) != nil {
                    // "Salt, as needed" → the name alone, amount 0
                    row = Ingredient(amount: 0, unit: "",
                                     name: toTaste.replacingAll(in: line, with: "")
                                        .trimmingCharacters(in: .whitespacesAndNewlines))
                } else {
                    row = IngredientParse.parse(line, lang: "en")
                }
                if !row.name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                    row.section = section
                    ingredients.append(row)
                    seenIngredients = true
                }
                continue
            }
            if !seenIngredients, title.isEmpty, length(line) <= 60,
               sentence.firstMatch(in: line) == nil {
                // a heading before the ingredient list is the recipe's name
                title = stepNumber.replacingFirst(in: line, with: "")
                continue
            }
            if seenIngredients, sectionLine.firstMatch(in: line) != nil, length(line) <= 34 {
                var header = line
                while header.hasSuffix(":") { header.removeLast() }
                section = titleCased(header.trimmingCharacters(in: .whitespacesAndNewlines))
                continue
            }
            if stepNumber.firstMatch(in: line) != nil
                || (seenIngredients && sentence.firstMatch(in: line) != nil) {
                steps.append(stepNumber.replacingFirst(in: line, with: ""))
                continue
            }
            // prose before the ingredients (an introduction) is dropped: the notebook
            // keeps method and function, not editorial (CLAUDE.md §1)
        }

        let finalTitle = !title.isEmpty ? title : !fallbackTitle.isEmpty ? fallbackTitle : "Untitled recipe"
        return PhotoDraft(title: finalTitle,
                          meta: meta.isEmpty ? nil : meta,
                          baseYield: baseYield,
                          yieldWord: yieldWord,
                          ingredients: ingredients,
                          steps: steps.map(step),
                          notes: notes)
    }

    /// The server's own test for "the deterministic pass found a recipe": below this it
    /// asks the local model to reformat the text (`passage_to_draft`).
    static func foundARecipe(_ draft: PhotoDraft) -> Bool {
        draft.ingredients.count >= 2 && !draft.steps.isEmpty
    }

    /// Pasted text structured on this device: the same envelope `POST /recipes/parse-text`
    /// answers with. The cook's own text, so public and with no source line; the gluten
    /// risks cover the rows and the method, as `gf_audit.risks_for` does.
    static func draft(fromPasted text: String) -> PassageDraft {
        let draft = parse(String(text.prefix(maxCharacters)))
        let rows = GlutenAudit.scan(draft.ingredients)
            .map { GFRisk(ingredient: $0.ingredient, term: $0.term, why: $0.why) }
        let method = GlutenAudit.scanSteps(draft.steps)
            .map { GFRisk(ingredient: "step \($0.step + 1)", term: $0.term, why: $0.why) }
        return PassageDraft(draft: draft, source: nil, isPrivate: false, gfRisks: rows + method)
    }
}

private extension String {
    /// Python's `str.rstrip()`.
    func trimmedTrailingWhitespace() -> String {
        var end = endIndex
        while end > startIndex, self[index(before: end)].isWhitespace { end = index(before: end) }
        return String(self[..<end])
    }
}
