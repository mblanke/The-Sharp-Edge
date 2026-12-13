import SwiftUI

/// Two or three dishes onto one plating time (Orchestrate.swift, slice 4e). The web's
/// /cook-together, for the surface most likely to be on the counter while it happens.
struct CookTogetherView: View {
    let slugs: [String]
    @EnvironmentObject var env: AppEnvironment
    @Environment(\.dismiss) private var dismiss
    @State private var recipes: [RecipeFull] = []
    @State private var error: String?
    @State private var target = Date()
    @State private var targetSet = false

    private var timeline: Orchestrate.Timeline {
        Orchestrate.plan(recipes.map { r in
            Orchestrate.PlanRecipe(slug: r.slug, title: r.title,
                                   steps: r.currentVersion.steps.map { .init(text: $0.text, timerSeconds: $0.timerSeconds) })
        })
    }

    /// Named per dish: three ingredient lists are in play and "soy sauce" is not enough
    /// to act on. The method too — a cook on this screen may never open the recipe pages.
    private var risky: [(title: String, names: [String])] {
        recipes.compactMap { r in
            let v = r.currentVersion
            let s = GlutenAudit.scanned(v.ingredients, v.steps)
            let names = s.risks.map(\.ingredient) + s.methodRisks.map { "step \($0.step + 1)" }
            return names.isEmpty ? nil : (r.title, names)
        }
    }

    var body: some View {
        NavigationStack {
            List {
                if let error {
                    Text(error).font(Typography.body(14)).foregroundStyle(Theme.accent)
                }
                ForEach(risky, id: \.title) { r in
                    Label("\(r.title): check for gluten — \(r.names.joined(separator: " · "))",
                          systemImage: "exclamationmark.triangle.fill")
                        .font(Typography.body(13)).foregroundStyle(Theme.ink)
                        .listRowBackground(Theme.accentWash)
                }
                Section {
                    DatePicker("Plate at", selection: $target, displayedComponents: .hourAndMinute)
                        .font(Typography.body(15, weight: .semibold))
                }
                .paperRow()
                Section {
                    TimelineView(.periodic(from: .now, by: 15)) { ctx in
                        let current = Orchestrate.currentEntry(timeline, targetMs: ms(target), nowMs: ms(ctx.date))
                        VStack(alignment: .leading, spacing: Theme.Space.s) {
                        ForEach(Array(timeline.entries.enumerated()), id: \.offset) { i, e in
                            HStack(alignment: .firstTextBaseline, spacing: Theme.Space.m) {
                                Text(target.addingTimeInterval(TimeInterval(e.startOffset)), style: .time)
                                    .font(Typography.mono(14, weight: i == current ? .semibold : .medium))
                                    .foregroundStyle(i == current ? Theme.accent : Theme.inkAccent)
                                    .frame(minWidth: 74, alignment: .leading)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text("\(e.title) · step \(e.stepIndex + 1)")
                                        .font(Typography.mono(11)).foregroundStyle(Theme.faint)
                                    Text(e.text).font(Typography.body(i == current ? 18 : 16)).foregroundStyle(Theme.ink)
                                }
                            }
                            .padding(.vertical, 4)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .accessibilityAddTraits(i == current ? .isSelected : [])
                        }
                        }
                    }
                } header: { SectionHeaderLabel(text: "Timeline") }
                .paperRow()
            }
            .paperList()
            .navigationTitle("Cook together")
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
        }
        .task { await load() }
        // A cook timeline that sleeps mid-braise is no timeline.
        .onAppear { UIApplication.shared.isIdleTimerDisabled = true }
        .onDisappear { UIApplication.shared.isIdleTimerDisabled = false }
    }

    private func ms(_ d: Date) -> Int { Int(d.timeIntervalSince1970 * 1000) }

    private func load() async {
        do {
            var out: [RecipeFull] = []
            for slug in slugs { out.append(try await env.dataSource.recipe(slug)) }
            recipes = out
            if !targetSet {
                // Default plating time: everything's cook time plus five minutes of headroom.
                target = Date().addingTimeInterval(TimeInterval(timeline.totalSeconds + 300))
                targetSet = true
            }
        } catch {
            self.error = (error as? APIError)?.errorDescription ?? error.localizedDescription
        }
    }
}
