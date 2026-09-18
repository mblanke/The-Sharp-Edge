<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLButtonAttributes } from 'svelte/elements';
  import type { IconName } from '$lib/icons';
  import { liftClass } from '$lib/motion';
  import Icon from './Icon.svelte';

  /** The pressable surface. Labels are mono, uppercase, tracked — the `label` role.
   *
   *  variant  primary   filled `--primary-deep`, `--off-white` text — the one action
   *           secondary the everyday outline on paper: `--line` border, blue text
   *           outline   the stronger blue outline; on a `--primary-deep` fill (`onFill`)
   *                     it is the translucent `--btn-outline`
   *           ghost     no border; on a fill it is the translucent `--btn-ghost` chip
   *  tone     accent    ochre — an action that changes something (edit, translate, remove)
   *           quiet     `--faint` text — cancel, print, close
   *  size     md 44 px · lg 48 px · xl 56 px (the cook-mode footer, for a wet hand).
   *           With no children and only an icon the button is square. */
  type Variant = 'primary' | 'secondary' | 'ghost' | 'outline';
  type Tone = 'default' | 'accent' | 'quiet';

  let {
    variant = 'secondary',
    tone = 'default',
    size = 'md',
    icon = undefined,
    iconAfter = undefined,
    loading = false,
    href = undefined,
    onFill = false,
    block = false,
    disabled = false,
    class: cls = '',
    children = undefined,
    ...rest
  }: {
    variant?: Variant;
    tone?: Tone;
    size?: 'md' | 'lg' | 'xl';
    icon?: IconName;
    iconAfter?: IconName;
    loading?: boolean;
    href?: string;
    onFill?: boolean;
    block?: boolean;
    disabled?: boolean;
    class?: string;
    children?: Snippet;
    download?: boolean | string;
    target?: string;
    rel?: string;
  } & Omit<HTMLButtonAttributes, 'class' | 'disabled'> = $props();

  const iconOnly = $derived(!children && Boolean(icon));
  const iconSize = $derived(size === 'md' ? 18 : 20);
  const height = $derived(size === 'xl' ? 'min-h-[56px] text-[12px]' : size === 'lg' ? 'min-h-[48px] text-[12px]' : 'min-h-[44px]');
  const width = $derived(
    iconOnly
      ? size === 'xl'
        ? 'min-w-[56px] px-0'
        : size === 'lg'
          ? 'min-w-[48px] px-0'
          : 'min-w-[44px] px-0'
      : size === 'md'
        ? 'px-4'
        : 'px-6'
  );

  const look = $derived.by(() => {
    switch (variant) {
      case 'primary':
        return tone === 'accent'
          ? 'border-accent bg-accent text-off-white'
          : 'border-primary-deep bg-primary-deep text-off-white';
      case 'outline':
        if (onFill) return 'border-[var(--btn-outline)] bg-transparent text-off-white';
        return tone === 'accent'
          ? 'border-accent bg-transparent text-accent'
          : tone === 'quiet'
            ? 'border-line bg-transparent text-faint'
            : 'border-primary bg-transparent text-ink-accent';
      case 'ghost':
        if (onFill) return 'border-transparent bg-[var(--btn-ghost)] text-off-white';
        return tone === 'accent'
          ? 'border-transparent bg-transparent text-accent'
          : tone === 'quiet'
            ? 'border-transparent bg-transparent text-faint'
            : 'border-transparent bg-transparent text-ink-accent';
      default:
        return tone === 'accent'
          ? 'border-accent bg-card text-accent'
          : tone === 'quiet'
            ? 'border-line bg-card text-faint'
            : 'border-line bg-card text-ink-accent';
    }
  });

  const classes = $derived(
    [
      'btn inline-flex items-center justify-center gap-2 rounded-chip border font-mono text-label uppercase whitespace-nowrap no-underline select-none',
      height,
      width,
      block ? 'flex w-full' : '',
      look,
      liftClass(),
      'disabled:pointer-events-none disabled:opacity-60 aria-disabled:pointer-events-none aria-disabled:opacity-60',
      cls
    ].join(' ')
  );
</script>

{#snippet inner()}
  {#if icon}<Icon name={icon} size={iconSize} />{/if}
  {#if children}{@render children()}{/if}
  {#if iconAfter}<Icon name={iconAfter} size={iconSize} />{/if}
{/snippet}

{#if href && !disabled && !loading}
  <a
    {href}
    class={classes}
    download={rest.download}
    target={rest.target}
    rel={rest.rel}
    aria-label={rest['aria-label']}
    title={rest.title}
    data-testid={rest['data-testid']}
    onclick={rest.onclick as never}
  >
    {@render inner()}
  </a>
{:else}
  <button
    type={rest.type ?? (href ? 'button' : undefined)}
    class={classes}
    disabled={disabled || loading}
    aria-busy={loading ? 'true' : undefined}
    {...rest}
  >
    {@render inner()}
  </button>
{/if}

<style>
  /* the press half of the lift verb — hover lives in .lift (tokens.css) */
  .btn:active:not(:disabled) {
    transform: translateY(1px);
  }
</style>
