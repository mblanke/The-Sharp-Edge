<script lang="ts">
  import { ICON_GRID, ICON_STROKE, ICONS, type IconName } from '$lib/icons';

  /** One inline SVG from the icon set (lib/icons.ts). Decorative by default —
   *  `aria-hidden` — unless a `label` makes it the control's accessible name. */
  let {
    name,
    size = 20,
    label = undefined,
    class: cls = ''
  }: { name: IconName; size?: number; label?: string; class?: string } = $props();
</script>

<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 {ICON_GRID} {ICON_GRID}"
  width={size}
  height={size}
  fill="none"
  stroke="currentColor"
  stroke-width={ICON_STROKE}
  stroke-linecap="round"
  stroke-linejoin="round"
  role={label ? 'img' : undefined}
  aria-label={label}
  aria-hidden={label ? undefined : 'true'}
  focusable="false"
  class="inline-block shrink-0 align-[-0.2em] {cls}"
  data-icon={name}
>
  <path d={ICONS[name]} />
</svg>
