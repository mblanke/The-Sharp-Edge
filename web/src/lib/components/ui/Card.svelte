<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLAttributes } from 'svelte/elements';
  import { liftClass } from '$lib/motion';

  /** The glaze on the porcelain: `--card` on `--line`. `lift` for a pressable card
   *  (a card that is a link lifts by default). Tones: `accent` is an ochre border for
   *  a card that is stale or unreachable; `warning` adds the ochre wash and ochre
   *  text for a GF flag or a form error; `paper` sinks a panel into the page ground. */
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
    tone?: 'default' | 'accent' | 'warning' | 'paper';
    size?: 'md' | 'sm';
    class?: string;
    children: Snippet;
  } & HTMLAttributes<HTMLElement> = $props();

  const classes = $derived(
    [
      'block border no-underline',
      size === 'sm' ? 'rounded-field p-3' : 'rounded-card p-4',
      tone === 'accent'
        ? 'border-accent bg-card text-ink'
        : tone === 'warning'
          ? 'border-accent bg-accent-wash text-accent'
          : tone === 'paper'
            ? 'border-line bg-paper text-ink'
            : 'border-line bg-card text-ink',
      liftClass(lift ?? Boolean(href)),
      cls
    ].join(' ')
  );
</script>

<svelte:element this={href ? 'a' : as} {href} class={classes} {...rest}>
  {@render children()}
</svelte:element>
