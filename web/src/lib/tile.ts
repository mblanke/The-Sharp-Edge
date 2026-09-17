/** A recipe without a photo gets the Faïence tile (shared/design/tile.svg) in one of
 *  four stable variants, chosen by a hash of its slug so the card looks the same on
 *  every device and every visit.
 *
 *  The hash is FNV-1a, 32-bit, over the slug's UTF-8 bytes. This TypeScript is the
 *  reference; shared/fixtures/tile.tileSeed.json pins it for the Swift (widget) and
 *  Python (print cards) ports, which are owed before either draws a tile. */

const FNV_OFFSET = 0x811c9dc5;
const FNV_PRIME = 0x01000193;

export function tileSeed(slug: string): number {
  let h = FNV_OFFSET;
  for (const byte of new TextEncoder().encode(slug)) {
    h ^= byte;
    h = Math.imul(h, FNV_PRIME) >>> 0;
  }
  return h >>> 0;
}

export interface TileVariant {
  /** degrees; the tile is four-fold symmetric, so only 0 and 45 read differently */
  rotate: 0 | 45;
  scale: 1 | 1.5;
}

export const TILE_VARIANTS: readonly TileVariant[] = [
  { rotate: 0, scale: 1 },
  { rotate: 45, scale: 1 },
  { rotate: 0, scale: 1.5 },
  { rotate: 45, scale: 1.5 }
];

export function tileVariant(slug: string): TileVariant {
  return TILE_VARIANTS[tileSeed(slug) & 3];
}
