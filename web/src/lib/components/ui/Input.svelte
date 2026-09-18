<script lang="ts">
  import type { HTMLInputAttributes } from 'svelte/elements';

  /** A text-like input on the card ground, the height of a Button. `mono` for a
   *  quantity, a count or an address — every number is mono. `shape` chip for a
   *  search box or a URL bar, field for a form. */
  let {
    value = $bindable(),
    el = $bindable(),
    mono = false,
    shape = 'field',
    class: cls = '',
    ...rest
  }: {
    value?: string | number | null;
    /** the element, for a page that must focus it (`bind:el`) */
    el?: HTMLInputElement | null;
    mono?: boolean;
    shape?: 'field' | 'chip';
    class?: string;
  } & Omit<HTMLInputAttributes, 'class' | 'value'> = $props();
</script>

<input
  bind:value
  bind:this={el}
  class="min-h-[44px] w-full border border-line bg-card text-body text-ink outline-none placeholder:text-faint focus:border-primary disabled:opacity-60 {shape ===
  'chip'
    ? 'rounded-chip px-5'
    : 'rounded-field px-3'} {mono ? 'qty' : ''} {cls}"
  {...rest}
/>
