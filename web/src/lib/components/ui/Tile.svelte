<script lang="ts">
  import tileSvg from '../../../../../shared/design/tile.svg?raw';
  import { tileVariant } from '$lib/tile';

  /** The Faïence tile for a recipe without a photo (shared/design/tile.svg), tiled
   *  edge to edge in the variant `tileVariant(slug)` picks — the same one on every
   *  device. Drawn in `--tile`: `--primary` by day, `--ink-accent` in the evening.
   *  Fills whatever box it is given; give it the photo's 3:2. */
  let { slug, label = undefined, class: cls = '' }: { slug: string; label?: string; class?: string } = $props();

  const uid = $props.id();
  const variant = $derived(tileVariant(slug));

  // the motif is one quadrant <g id="q"> reused four times; several tiles on one
  // page must not share a fragment id, so the id is per instance
  const motif = $derived(
    tileSvg
      .replace(/<\?xml[^>]*\?>/, '')
      .replace(/<!--[\s\S]*?-->/g, '')
      .replace(/id="q"/g, `id="q-${uid}"`)
      .replace(/href="#q"/g, `href="#q-${uid}"`)
  );
</script>

<svg
  class="block h-full w-full text-tile {cls}"
  role={label ? 'img' : undefined}
  aria-label={label}
  aria-hidden={label ? undefined : 'true'}
  data-tile-variant="r{variant.rotate}s{variant.scale}"
>
  <defs>
    <pattern
      id="tile-{uid}"
      patternUnits="userSpaceOnUse"
      width="120"
      height="120"
      patternTransform="rotate({variant.rotate}) scale({variant.scale})"
    >
      <!-- eslint-disable-next-line svelte/no-at-html-tags -- our own checked-in SVG -->
      {@html motif}
    </pattern>
  </defs>
  <rect width="100%" height="100%" fill="url(#tile-{uid})" />
</svg>
