import SwiftUI

extension TileView {
    /// The tile a recipe wears: the variant its slug picks, so the same recipe looks
    /// the same on every device and on the web (`Tile.variant`, pinned by
    /// `shared/fixtures/tile.tileSeed.json`).
    ///
    /// Only the app can do this — `Domain/Tile.swift` is not compiled into the widget,
    /// which draws the plain tile instead.
    init(slug: String) {
        let variant = Tile.variant(slug)
        self.init(rotation: Double(variant.rotate), scale: variant.scale)
    }
}

/// The hero of a recipe with no photograph: its tile, at 3:2 like a photo would be,
/// so the page does not jump when one is added later.
struct TileHero: View {
    let slug: String

    var body: some View {
        TileView(slug: slug)
            .aspectRatio(3.0 / 2.0, contentMode: .fit)
            .frame(maxWidth: .infinity)
            .clipShape(RoundedRectangle(cornerRadius: Theme.Radius.lg, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Theme.Radius.lg, style: .continuous)
                .stroke(Theme.line, lineWidth: 1))
    }
}
