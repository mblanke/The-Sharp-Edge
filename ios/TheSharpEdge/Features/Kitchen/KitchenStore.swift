import SwiftUI

/// Who the kitchen cooks for, what is in the house, and the gear it owns
/// (docs/next-version.md, slice 4). The recipe page, "what can I make" and the scale ceiling read
/// these, so every editor ships before the feature that reads it — an empty list would
/// make each of those screens look broken.
@MainActor
final class KitchenStore: ObservableObject {
    @Published var diners: [Diner] = []
    @Published var pantry: [PantryItem] = []
    @Published var gear: [Gear] = []
    @Published var canMake: [PantryMatch] = []
    @Published var isLoading = false
    @Published var error: String?

    func load(_ source: DataSource) async {
        isLoading = true
        error = nil
        do {
            async let d = source.diners()
            async let p = source.pantry()
            async let g = source.gear()
            (diners, pantry, gear) = try await (d, p, g)
            canMake = (try? await source.whatCanIMake()) ?? []
        } catch {
            report(error)
        }
        isLoading = false
    }

    func saveDiner(_ source: DataSource, id: UUID?, _ body: DinerIn) async {
        await attempt { _ = try await source.saveDiner(id: id, body); self.diners = try await source.diners() }
    }

    func deleteDiner(_ source: DataSource, _ id: UUID) async {
        await attempt { try await source.deleteDiner(id); self.diners = try await source.diners() }
    }

    /// Accepts "eggs, butter\nflour": one item per comma or line.
    func addToPantry(_ source: DataSource, _ text: String) async {
        let names = text.split(whereSeparator: { $0 == "," || $0.isNewline })
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }
        guard !names.isEmpty else { return }
        await attempt { self.pantry = try await source.pantryAdd(names); self.canMake = try await source.whatCanIMake() }
    }

    func removeFromPantry(_ source: DataSource, _ key: String) async {
        await attempt {
            try await source.pantryRemove(key)
            self.pantry = try await source.pantry()
            self.canMake = try await source.whatCanIMake()
        }
    }

    func saveGear(_ source: DataSource, id: UUID?, _ body: GearIn) async {
        await attempt { _ = try await source.saveGear(id: id, body); self.gear = try await source.gear() }
    }

    func deleteGear(_ source: DataSource, _ id: UUID) async {
        await attempt { try await source.deleteGear(id); self.gear = try await source.gear() }
    }

    private func attempt(_ work: () async throws -> Void) async {
        error = nil
        do { try await work() } catch { report(error) }
    }

    private func report(_ error: Error) {
        self.error = (error as? APIError)?.errorDescription ?? error.localizedDescription
    }
}
