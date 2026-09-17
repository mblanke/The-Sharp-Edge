<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLAttributes } from 'svelte/elements';
  import { liftClass } from '$lib/motion';

  /** The glaze on the porcelain: `--card` on `--line`. `lift` for a pressable card
   *  (a card that is a link lifts by default); `tone` ochre marks a card that is
   *  stale, unreachable or a warning; `paper` sinks a panel into the page ground. */
  let {
    as = 'div',
    href = undefined,
    lift = undefined,
    tone = 'default',
    size = 'md',
    class: cls = '',
    children,
    ...rest
  }: {
    as?: 'div' | 'article' | 'section' | 'li' | 'aside' | 'nav';
    href?: string;
    lift?: boolean;
    tone?: 'default' | 'accent' | 'paper';
    size?: 'md' | 'sm';
    class?: string;
    children: Snippet;
  } & HTMLAttributes<HTMLElement> = $props();

  const classes = $derived(
    [
      'block border text-ink no-underline',
      size === 'sm' ? 'rounded-field p-3' : 'rounded-card p-4',
      tone === 'accent'
        ? 'border-accent bg-card'
        : tone === 'paper'
          ? 'border-line bg-paper'
          : 'border-line bg-card',
      liftClass(lift ?? Boolean(href)),
      cls
    ].join(' ')
  );
</script>

<svelte:element this={href ? 'a' : as} {href} class={classes} {...rest}>
  {@render children()}
</svelte:element>
