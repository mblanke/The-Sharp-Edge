import Foundation

/// The Faïence tile variant for a recipe without a photo.
///
/// A port of `web/src/lib/tile.ts`, the reference implementation, pinned by
/// `shared/fixtures/tile.tileSeed.json`. FNV-1a, 32-bit, over the slug's UTF-8 bytes;
/// the low two bits pick one of four stable variants so a card looks the same on every
/// device and in the widget.
enum Tile {

    static let fnvOffset: UInt32 = 0x811C_9DC5
    static let fnvPrime: UInt32 = 0x0100_0193

    struct Variant: Equatable {
        /// degrees; the tile is four-fold symmetric, so only 0 and 45 read differently
        let rotate: Int
        let scale: Double
    }

    static let variants: [Variant] = [
        Variant(rotate: 0, scale: 1), Variant(rotate: 45, scale: 1),
        Variant(rotate: 0, scale: 1.5), Variant(rotate: 45, scale: 1.5),
    ]

    static func seed(_ slug: String) -> UInt32 {
        var h = fnvOffset
        for byte in slug.utf8 {
            h ^= UInt32(byte)
            h = h &* fnvPrime
        }
        return h
    }

    static func variant(_ slug: String) -> Variant {
        variants[Int(seed(slug) & 3)]
    }
}
