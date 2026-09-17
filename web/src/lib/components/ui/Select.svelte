<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLSelectAttributes } from 'svelte/elements';
  import Icon from './Icon.svelte';

  /** A native <select> drawn as ours: `appearance: none` and a chevron from the icon
   *  set, the height of a Button. Pass `options` or your own <option>s as children.
   *  `shape` chip for a scope picker in a toolbar, field for a form. `active` draws
   *  the blue border of a filter that is narrowing something. */
  let {
    value = $bindable(),
    options = undefined,
    shape = 'field',
    mono = false,
    active = false,
    class: cls = '',
    children = undefined,
    ...rest
  }: {
    value?: string | number | null;
    options?: { value: string; label: string }[];
    shape?: 'field' | 'chip';
    mono?: boolean;
    active?: boolean;
    class?: string;
    children?: Snippet;
  } & Omit<HTMLSelectAttributes, 'class' | 'value'> = $props();
</script>

<span class="relative inline-grid w-full items-center {cls}">
  <select
    bind:value
    class="min-h-[44px] w-full appearance-none border bg-card pr-10 text-ink outline-none focus:border-primary disabled:opacity-60 {shape ===
    'chip'
      ? 'rounded-chip pl-4'
      : 'rounded-field pl-3'} {mono ? 'font-mono text-[12px]' : 'text-body'} {active ? 'border-primary' : 'border-line'}"
    {...rest}
  >
    {#if options}
      {#each options as o (o.value)}
        <option value={o.value}>{o.label}</option>
      {/each}
    {:else if children}
      {@render children()}
    {/if}
  </select>
  <Icon name="chevron-down" size={18} class="pointer-events-none absolute right-3 text-faint" />
</span>
