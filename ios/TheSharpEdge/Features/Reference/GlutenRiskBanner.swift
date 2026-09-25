import SwiftUI

/// What `Domain/GlutenAudit.swift` has to say, put in front of a cook.
///
/// The audit has been ported, fixture-pinned and held to the server case for case since
/// the parity contract was written — and until this view existed it was read by nothing
/// but `Domain/Constraints.swift`. The iPad ran every rule and told nobody. In local
/// notebook mode there is no server to catch it either, which is exactly the case
/// CLAUDE.md §14 calls out: the Swift answer is the one a cook acts on. §1 makes that
/// load-bearing — a member of the household has celiac.
///
/// Ochre, because the design language reserves it for change and warning, and never red:
/// this is "check the label", not "this will hurt you". The audit finds *possible* hidden
/// gluten — soy sauce that is usually wheat-brewed, a bouillon cube that might hide it —
/// and says so in the same words the web uses, so a cook reading one screen recognises
/// the other.
struct GlutenRiskBanner: View {
    let risks: [GlutenAudit.Risk]

    var body: some View {
        if !risks.isEmpty {
            HStack(alignment: .firstTextBaseline, spacing: Theme.Space.s) {
                Image(systemName: "exclamationmark.triangle.fill")
                    .font(Typography.body(13))
                    .foregroundStyle(Theme.accent)
                VStack(alignment: .leading, spacing: 2) {
                    Text("check the label for gluten: " + names)
                        .font(Typography.body(13))
                        .foregroundStyle(Theme.ink)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .padding(Theme.Space.m)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.accentWash, in: RoundedRectangle(cornerRadius: Theme.Radius.lg, style: .continuous))
            .accessibilityElement(children: .combine)
            .accessibilityLabel("Possible hidden gluten: " + reasons)
        }
    }

    private var names: String { Self.shortNames(risks).joined(separator: " · ") }

    /// Everything before the first comma — "beef chuck, cut into cubes" is "beef chuck" —
    /// de-duplicated, in the order the recipe lists them. The web does the same
    /// (`name.split(',')[0]`), and the two warnings have to read alike: a cook who checked
    /// a label on the iPad should recognise the same line on the phone.
    static func shortNames(_ risks: [GlutenAudit.Risk]) -> [String] {
        var seen: [String] = []
        for r in risks {
            let short = r.ingredient.split(separator: ",").first.map(String.init) ?? r.ingredient
            let trimmed = short.trimmingCharacters(in: .whitespaces)
            if !trimmed.isEmpty && !seen.contains(trimmed) { seen.append(trimmed) }
        }
        return seen
    }

    /// VoiceOver gets the reason, not just the noun — "soy sauce, usually wheat-brewed"
    /// is the sentence that lets a cook decide, and it is the whole point of the rule
    /// carrying a `why`.
    private var reasons: String {
        risks.map { "\($0.ingredient), \($0.why)" }.joined(separator: "; ")
    }
}

/// The per-row marker: a quiet `gf?` beside an ingredient the audit flagged.
struct GlutenRiskMarker: View {
    var body: some View {
        Text("gf?")
            .font(Typography.mono(10, weight: .semibold))
            .tracking(0.8)
            .foregroundStyle(Theme.accent)
            .accessibilityLabel("check the label for gluten")
    }
}

/// What the audit checked, when it found nothing.
///
/// `scan` returns an empty list for a clean recipe and an empty list for no recipe at
/// all, so a screen that only renders risks says exactly the same thing — nothing — for
/// "eighteen rules ran over eleven ingredients" and "nothing ran". This is the quiet
/// half of that distinction.
///
/// It never says *safe*. The rules are eighteen regexes over the words a cook typed;
/// they do not know what is in the jar. "Nothing found" is what actually happened, and
/// it is the strongest honest claim available (CLAUDE.md §1).
struct GlutenCheckedNote: View {
    let scanned: GlutenAudit.Scanned

    private var steps: String {
        scanned.stepsChecked > 0 ? " · \(scanned.stepsChecked) steps" : ""
    }

    /// Whether the scan ran over anything at all. Gated on `checked > 0` alone, a recipe
    /// with no ingredient rows and a clean method — a photographed page whose rows all
    /// landed in the method — printed nothing, the same blank as an unaudited one.
    static func ranOverSomething(_ scanned: GlutenAudit.Scanned) -> Bool {
        scanned.checked > 0 || scanned.stepsChecked > 0
    }

    var body: some View {
        if scanned.risks.isEmpty && scanned.methodRisks.isEmpty {
            if Self.ranOverSomething(scanned) {
                Text("\(scanned.rules) hidden-gluten rules · \(scanned.checked) ingredients"
                     + "\(steps) · nothing found")
                    .font(Typography.mono(10, weight: .semibold))
                    .tracking(0.6)
                    .foregroundStyle(Theme.faint)
                    .accessibilityLabel(
                        "Checked \(scanned.checked) ingredients and \(scanned.stepsChecked) "
                        + "steps against \(scanned.rules) hidden-gluten rules. Nothing found.")
            } else {
                // Not "nothing found": nothing ran. The two must never read alike (§1).
                Text("nothing to check yet — no ingredients or method")
                    .font(Typography.mono(10, weight: .semibold))
                    .tracking(0.6)
                    .foregroundStyle(Theme.accent)
                    .accessibilityLabel("Nothing to check yet: this recipe has no ingredients or method.")
            }
        }
    }
}

/// What the shopping list will ask about, which the rules do not.
///
/// The rules and the shop tier are two tiers on purpose: a broth or a paprika is fine
/// made from scratch and hides wheat once jarred, so the question belongs where you are
/// holding the jar. What was not decided is that a recipe page should print "nothing
/// found" over a row its own shopping list flags (CLAUDE.md §1).
struct GlutenLabelNote: View {
    let names: [String]

    var body: some View {
        if !names.isEmpty {
            Text("On the shopping list, read the label: "
                 + names.map { $0.components(separatedBy: ",").first ?? $0 }
                        .joined(separator: " · "))
                .font(Typography.mono(10, weight: .semibold))
                .tracking(0.6)
                .foregroundStyle(Theme.accent)
        }
    }
}

/// Gluten the method names, which the ingredient list does not.
///
/// The audit read ingredient rows and nothing else, so a recipe that dredges the beef
/// in flour had a clean list and the note above said so (CLAUDE.md §1).
struct GlutenMethodBanner: View {
    let risks: [GlutenAudit.MethodRisk]

    static func spoken(_ risks: [GlutenAudit.MethodRisk]) -> String {
        let parts = risks.map { "step \($0.step + 1), \($0.why)" }
        return "Gluten in the method: " + parts.joined(separator: "; ")
    }

    var body: some View {
        if !risks.isEmpty {
            VStack(alignment: .leading, spacing: 2) {
                ForEach(risks, id: \.step) { risk in
                    Text("Step \(risk.step + 1) — \(risk.why)")
                        .font(Typography.mono(11, weight: .semibold))
                }
            }
            .padding(Theme.Space.s)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.accentWash)
            .foregroundStyle(Theme.ink)
            .clipShape(RoundedRectangle(cornerRadius: Theme.Radius.sm))
            .accessibilityLabel(Self.spoken(risks))
        }
    }
}
