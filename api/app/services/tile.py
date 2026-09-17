"""The Faïence tile variant for a recipe without a photo.

A port of `web/src/lib/tile.ts`, which is the reference implementation, pinned by
`shared/fixtures/tile.tileSeed.json`. The hash is FNV-1a, 32-bit, over the slug's
UTF-8 bytes; the low two bits pick one of four stable variants so a card looks the
same on every device, on the print cards, and in the widget.
"""

from __future__ import annotations

FNV_OFFSET = 0x811C9DC5
FNV_PRIME = 0x01000193

#: (rotate degrees, scale). The tile is four-fold symmetric, so only 0 and 45 differ.
TILE_VARIANTS: tuple[tuple[int, float], ...] = ((0, 1.0), (45, 1.0), (0, 1.5), (45, 1.5))


def tile_seed(slug: str) -> int:
    h = FNV_OFFSET
    for byte in slug.encode("utf-8"):
        h ^= byte
        h = (h * FNV_PRIME) & 0xFFFFFFFF
    return h


def tile_variant(slug: str) -> dict:
    rotate, scale = TILE_VARIANTS[tile_seed(slug) & 3]
    return {"rotate": rotate, "scale": scale}
