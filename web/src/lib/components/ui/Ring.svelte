<script lang="ts">
  import type { Snippet } from 'svelte';
  import { arcDasharray, RING, ringTone } from '$lib/motion';

  /** A timer's arc. `fraction` is what is left (1 = full); `remaining` in seconds
   *  drives the last-60-seconds ochre; `done` pulses once and stays ochre. The arc
   *  drains on the wall clock: between ticks it slides for one second (`.ring-arc`
   *  in tokens.css), or steps when motion is reduced. Whatever goes in the middle
   *  (the mono time) is the children. */
  let {
    fraction,
    remaining = Infinity,
    done = false,
    size = 120,
    stroke = 6,
    label = undefined,
    class: cls = '',
    children = undefined
  }: {
    fraction: number;
    remaining?: number;
    done?: boolean;
    size?: number;
    stroke?: number;
    label?: string;
    class?: string;
    children?: Snippet;
  } = $props();

  const tone = $derived(ringTone(remaining, done));
</script>

<div
  class="relative inline-grid shrink-0 place-items-center {cls}"
  style:width="{size}px"
  style:height="{size}px"
  role={label ? 'img' : undefined}
  aria-label={label}
  data-ring-tone={tone}
  data-ring-done={done ? 'true' : undefined}
>
  <svg viewBox="0 0 100 100" width={size} height={size} class="ring -rotate-90" class:ring-done={done} aria-hidden="true">
    <circle cx="50" cy="50" r="44" pathLength={RING.pathLength} fill="none" class="stroke-line" stroke-width={stroke} />
    <circle
      cx="50"
      cy="50"
      r="44"
      pathLength={RING.pathLength}
      fill="none"
      stroke="currentColor"
      stroke-width={stroke}
      stroke-linecap="round"
      stroke-dasharray={arcDasharray(fraction)}
      class="ring-arc {tone === 'accent' ? 'text-accent' : 'text-ink-accent'}"
    />
  </svg>
  {#if children}
    <div class="absolute inset-0 grid place-items-center">{@render children()}</div>
  {/if}
</div>
