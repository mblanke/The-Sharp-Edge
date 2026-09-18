<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLButtonAttributes } from 'svelte/elements';
  import type { IconName } from '$lib/icons';
  import { liftClass } from '$lib/motion';
  import Icon from './Icon.svelte';

  /** A pill: a nav destination (`href`), a filter or a choice (`selected`). Selected
   *  is the `--primary-deep` fill; the `accent` tone marks a filter that narrows
   *  (an ochre outline, never a fill); `quiet` is the faint outline of an unselected
   *  choice in a group. An icon inside a chip is 20 px (the design language). */
  let {
    selected = false,
    href = undefined,
    count = undefined,
    icon = undefined,
    tone = 'default',
    size = 'md',
    class: cls = '',
    children = undefined,
    ...rest
  }: {
    selected?: boolean;
    href?: string;
    count?: number | string;
    icon?: IconName;
    tone?: 'default' | 'accent' | 'quiet';
    size?: 'md' | 'sm';
    class?: string;
    children?: Snippet;
    'aria-current'?: 'page' | 'true';
  } & Omit<HTMLButtonAttributes, 'class'> = $props();

  const look = $derived(
    selected
      ? tone === 'accent'
        ? 'border-accent bg-card text-accent'
        : 'border-primary-deep bg-primary-deep text-off-white'
      : tone === 'quiet' || tone === 'accent'
        ? 'border-line bg-transparent text-faint'
        : 'border-line bg-card text-ink-accent'
  );

  const classes = $derived(
    [
      'inline-flex items-center gap-1.5 rounded-chip border font-mono text-label uppercase whitespace-nowrap no-underline select-none',
      size === 'sm' ? 'min-h-[36px] px-3 text-[10.5px]' : 'min-h-[44px] px-4',
      look,
      liftClass(),
      'disabled:pointer-events-none disabled:opacity-40',
      cls
    ].join(' ')
  );
</script>

{#snippet inner()}
  {#if icon}<Icon name={icon} size={size === 'sm' ? 16 : 20} />{/if}
  {#if children}{@render children()}{/if}
  {#if count !== undefined}<span class="qty text-[10px] opacity-80">{count}</span>{/if}
{/snippet}

{#if href}
  <a
    {href}
    class={classes}
    aria-current={rest['aria-current'] ?? (selected ? 'page' : undefined)}
    aria-label={rest['aria-label']}
    title={rest.title}
    data-testid={rest['data-testid']}
    onclick={rest.onclick as never}
  >
    {@render inner()}
  </a>
{:else}
  <button type="button" class={classes} aria-pressed={selected} {...rest}>
    {@render inner()}
  </button>
{/if}
