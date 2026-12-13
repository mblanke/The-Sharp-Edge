import SwiftUI

/// The kitchen: who eats here, what is in the house, and the batterie.
/// Works the same in server and local notebook mode — `DataSource` decides where it lives.
struct KitchenView: View {
    enum Tab: String, CaseIterable, Identifiable {
        case table = "Table", pantry = "Pantry", batterie = "Batterie"
        var id: String { rawValue }
    }

    @EnvironmentObject var env: AppEnvironment
    /// Opens a recipe from "what can I make".
    var onOpenRecipe: (String) -> Void = { _ in }
    @StateObject private var store = KitchenStore()
    @State private var tab: Tab = .table
    @State private var pantryText = ""
    @State private var dinerDraft: DinerSheet.Draft?
    @State private var gearDraft: GearSheet.Draft?

    var body: some View {
        List {
            Section {
                Picker("Section", selection: $tab) {
                    ForEach(Tab.allCases) { Text($0.rawValue).tag($0) }
                }
                .pickerStyle(.segmented)
                .listRowBackground(Color.clear)
            }
            if let error = store.error {
                Section { Text(error).font(Typography.body(14)).foregroundStyle(Theme.accent) }.paperRow()
            }
            switch tab {
            case .table: tableSection
            case .pantry: pantrySection
            case .batterie: gearSection
            }
        }
        .paperList()
        .navigationTitle("Kitchen")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                switch tab {
                case .table: Button { dinerDraft = .init() } label: { Label("Add diner", systemImage: "person.badge.plus") }
                case .batterie: Button { gearDraft = .init() } label: { Label("Add gear", systemImage: "plus") }
                case .pantry: EmptyView()
                }
            }
        }
        .sheet(item: $dinerDraft) { draft in
            DinerSheet(draft: draft) { id, body in Task { await store.saveDiner(env.dataSource, id: id, body) } }
        }
        .sheet(item: $gearDraft) { draft in
            GearSheet(draft: draft) { id, body in Task { await store.saveGear(env.dataSource, id: id, body) } }
        }
        .task(id: env.generation) { await store.load(env.dataSource) }
        .refreshable { await store.load(env.dataSource) }
    }

    // MARK: Table

    @ViewBuilder private var tableSection: some View {
        Section {
            if store.diners.isEmpty && !store.isLoading {
                Text("Add the people you cook for. A celiac diner turns on the shared-gear warning on every recipe.")
                    .font(Typography.body(14)).foregroundStyle(Theme.faint)
            }
            ForEach(store.diners) { diner in
                Button { dinerDraft = .init(diner) } label: {
                    VStack(alignment: .leading, spacing: 4) {
                        HStack {
                            Text(diner.name).font(Typography.body(16, weight: .medium)).foregroundStyle(Theme.ink)
                            if !diner.household { Chip(text: "guest") }
                        }
                        if !diner.constraints.isEmpty {
                            Text(diner.constraints.map { Constraints.labels[$0] ?? $0 }.joined(separator: " · "))
                                .font(Typography.mono(12)).foregroundStyle(Theme.accent)
                        }
                    }
                    .frame(minHeight: Theme.minTouch, alignment: .leading)
                }
            }
            .onDelete { idx in
                let ids = idx.map { store.diners[$0].id }
                Task { for id in ids { await store.deleteDiner(env.dataSource, id) } }
            }
        } header: { SectionHeaderLabel(text: "Who eats here") }
        .paperRow()
    }

    // MARK: Pantry

    @ViewBuilder private var pantrySection: some View {
        Section {
            HStack {
                TextField("Add — eggs, butter, flour", text: $pantryText)
                    .font(Typography.body(15))
                    .submitLabel(.done)
                    .onSubmit(addPantry)
                Button("Add", action: addPantry).disabled(pantryText.trimmingCharacters(in: .whitespaces).isEmpty)
            }
            .frame(minHeight: Theme.minTouch)
            ForEach(store.pantry) { item in
                Text(item.name).font(Typography.body(15)).frame(minHeight: Theme.minTouch, alignment: .leading)
            }
            .onDelete { idx in
                let keys = idx.map { store.pantry[$0].key }
                Task { for key in keys { await store.removeFromPantry(env.dataSource, key) } }
            }
        } header: { SectionHeaderLabel(text: "In the house") }
        .paperRow()
        if !store.pantry.isEmpty && !store.canMake.isEmpty {
            Section {
                ForEach(store.canMake.prefix(12)) { match in
                    Button { onOpenRecipe(match.slug) } label: {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(match.title).font(Typography.body(16, weight: .medium)).foregroundStyle(Theme.ink)
                            Text(match.missing == 0 ? "everything's here"
                                 : "need \(match.missingNames.joined(separator: ", "))")
                                .font(Typography.mono(12))
                                .foregroundStyle(match.missing == 0 ? Theme.inkAccent : Theme.faint)
                                .lineLimit(2)
                        }
                        .frame(minHeight: Theme.minTouch, alignment: .leading)
                    }
                }
            } header: { SectionHeaderLabel(text: "What you can make") }
            .paperRow()
        }
        // The device clock and the default region: no setting until someone lives elsewhere.
        let good = Season.whatsGood(month: Calendar.current.component(.month, from: Date()))
        if !good.isEmpty {
            Section {
                Text(good.joined(separator: " · "))
                    .font(Typography.body(15)).foregroundStyle(Theme.ink)
            } header: { SectionHeaderLabel(text: "In season now") }
            .paperRow()
        }
    }

    private func addPantry() {
        let text = pantryText
        pantryText = ""
        Task { await store.addToPantry(env.dataSource, text) }
    }

    // MARK: Batterie

    @ViewBuilder private var gearSection: some View {
        Section {
            if store.gear.isEmpty && !store.isLoading {
                Text("Add pots and pans with their volume: the scale stepper stops at the largest one you own.")
                    .font(Typography.body(14)).foregroundStyle(Theme.faint)
            }
            ForEach(store.gear) { item in
                Button { gearDraft = .init(item) } label: {
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(item.name).font(Typography.body(16, weight: .medium)).foregroundStyle(Theme.ink)
                            Text(item.kind).font(Typography.mono(11)).foregroundStyle(Theme.faint)
                        }
                        Spacer()
                        if let ml = item.capacityMl { MonoQuantity(text: GearSheet.litres(ml), flashing: false, size: 14) }
                        if item.gfDedicated { GFBadge(gf: true) }
                    }
                    .frame(minHeight: Theme.minTouch)
                }
            }
            .onDelete { idx in
                let ids = idx.map { store.gear[$0].id }
                Task { for id in ids { await store.deleteGear(env.dataSource, id) } }
            }
        } header: { SectionHeaderLabel(text: "The batterie") }
        .paperRow()
    }
}

// MARK: - Sheets

struct DinerSheet: View {
    struct Draft: Identifiable {
        var id = UUID()
        var dinerID: UUID?
        var body = DinerIn(name: "")
        init() {}
        init(_ d: Diner) { dinerID = d.id; body = DinerIn(name: d.name, constraints: d.constraints, household: d.household) }
    }

    @State var draft: Draft
    var onSave: (UUID?, DinerIn) -> Void
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                TextField("Name", text: $draft.body.name)
                Toggle("Lives here (not a guest)", isOn: $draft.body.household)
                Section("Cannot eat") {
                    ForEach(Constraints.all, id: \.self) { c in
                        Toggle(Constraints.labels[c] ?? c, isOn: Binding(
                            get: { draft.body.constraints.contains(c) },
                            set: { on in
                                draft.body.constraints.removeAll { $0 == c }
                                if on { draft.body.constraints.append(c) }
                            }))
                    }
                }
            }
            .paperForm()
            .navigationTitle(draft.dinerID == nil ? "Add diner" : "Edit diner")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") { onSave(draft.dinerID, draft.body); dismiss() }
                        .disabled(draft.body.name.trimmingCharacters(in: .whitespaces).isEmpty)
                }
            }
        }
    }
}

struct GearSheet: View {
    struct Draft: Identifiable {
        var id = UUID()
        var gearID: UUID?
        var body = GearIn(kind: "pot", name: "")
        /// Edited in litres: nobody knows their stockpot in millilitres.
        var litres = ""
        init() {}
        init(_ g: Gear) {
            gearID = g.id
            body = GearIn(kind: g.kind, name: g.name, capacityMl: g.capacityMl, widthMm: g.widthMm,
                          depthMm: g.depthMm, count: g.count, gfDedicated: g.gfDedicated, notes: g.notes)
            litres = g.capacityMl.map { GearSheet.number($0 / 1000) } ?? ""
        }
    }

    @State var draft: Draft
    var onSave: (UUID?, GearIn) -> Void
    @Environment(\.dismiss) private var dismiss

    static func number(_ v: Double) -> String { v == v.rounded() ? String(Int(v)) : String(format: "%.1f", v) }
    static func litres(_ ml: Double) -> String { "\(number(ml / 1000)) L" }

    var body: some View {
        NavigationStack {
            Form {
                TextField("Name — e.g. Le Creuset 5.5", text: $draft.body.name)
                Picker("Kind", selection: $draft.body.kind) {
                    ForEach(Equipment.kinds, id: \.self) { Text($0.capitalized).tag($0) }
                }
                TextField("Volume in litres", text: $draft.litres).keyboardType(.decimalPad)
                Stepper("How many: \(draft.body.count)", value: $draft.body.count, in: 0...20)
                Toggle("Gluten-free use only", isOn: $draft.body.gfDedicated)
            }
            .paperForm()
            .navigationTitle(draft.gearID == nil ? "Add gear" : "Edit gear")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        var body = draft.body
                        let l = Double(draft.litres.replacingOccurrences(of: ",", with: "."))
                        body.capacityMl = l.flatMap { $0 > 0 ? $0 * 1000 : nil }
                        onSave(draft.gearID, body)
                        dismiss()
                    }
                    .disabled(draft.body.name.trimmingCharacters(in: .whitespaces).isEmpty)
                }
            }
        }
    }
}
