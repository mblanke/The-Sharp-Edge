import SwiftUI

/// Can the people who live here eat this, and is any of the gear it reaches for
/// shared with gluten? Computed on the device from the Kitchen lists (slice 4), so it
/// answers the same in local notebook mode as in server mode.
struct TableVerdictCard: View {
    let verdict: Constraints.Result?
    let sharedGear: [Equipment.Contamination]
    let steps: [Step]
    var unknown = false

    var body: some View {
        if unknown {
            Label("Couldn't check this against who's eating or the shared gear", systemImage: "exclamationmark.triangle.fill")
                .font(Typography.body(13))
                .foregroundStyle(Theme.ink)
                .padding(Theme.Space.m)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Theme.accentWash, in: RoundedRectangle(cornerRadius: Theme.Radius.lg, style: .continuous))
        } else if verdict != nil || !sharedGear.isEmpty {
            VStack(alignment: .leading, spacing: Theme.Space.s) {
                if let verdict {
                    Label(headline(verdict.verdict), systemImage: verdict.verdict == .ok ? "checkmark.circle" : "person.2.badge.gearshape")
                        .font(Typography.body(14, weight: .semibold))
                        .foregroundStyle(verdict.verdict == .ok ? Theme.inkAccent : Theme.accent)
                    ForEach(Array(verdict.issues.enumerated()), id: \.offset) { _, issue in
                        Text(line(issue))
                            .font(Typography.body(13))
                            .foregroundStyle(Theme.ink)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                if !sharedGear.isEmpty {
                    Label("Shared gear — a celiac is eating", systemImage: "exclamationmark.triangle.fill")
                        .font(Typography.body(14, weight: .semibold))
                        .foregroundStyle(Theme.accent)
                    ForEach(Array(sharedGear.enumerated()), id: \.offset) { _, g in
                        Text(gearLine(g))
                            .font(Typography.body(13))
                            .foregroundStyle(Theme.ink)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            .padding(Theme.Space.m)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.accentWash, in: RoundedRectangle(cornerRadius: Theme.Radius.lg, style: .continuous))
            .accessibilityElement(children: .combine)
        }
    }

    private func headline(_ v: Constraints.Verdict) -> String {
        switch v {
        case .ok: return "Everyone here can eat this"
        case .swap: return "Fine with a swap"
        case .warn: return "Check before serving"
        case .fail: return "Not as written"
        }
    }

    private func line(_ i: Constraints.Issue) -> String {
        let who = i.diners.isEmpty ? "" : i.diners.joined(separator: ", ") + ": "
        let what = i.ingredient.map { "\($0) — " } ?? ""
        return "\(who)\(what)\(i.reason)"
    }

    private func gearLine(_ g: Equipment.Contamination) -> String {
        let step = g.stepIndex.flatMap { steps.indices.contains($0) ? "step \($0 + 1): " : nil } ?? ""
        return "\(step)\(g.name) is shared. Use one kept gluten-free, or scrub it first."
    }
}
