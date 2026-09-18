<script lang="ts">
  import type { HTMLInputAttributes } from 'svelte/elements';
  import Icon from './Icon.svelte';

  /** A tick a cook can hit with a wet hand: the native checkbox stays for the
   *  keyboard and the screen reader, the box we draw is 24 px inside a 44 px target,
   *  and the tick is ochre — ticking a line is a change. */
  let {
    checked = $bindable(false),
    label = undefined,
    submitOnChange = false,
    class: cls = '',
    ...rest
  }: {
    checked?: boolean;
    label?: string;
    /** submit the surrounding form when it is ticked — a list that saves itself */
    submitOnChange?: boolean;
    class?: string;
  } & Omit<HTMLInputAttributes, 'class' | 'checked' | 'type'> = $props();
</script>

<label class="inline-flex min-h-[44px] cursor-pointer items-center gap-2 select-none {cls}">
  <span class="grid h-11 w-11 shrink-0 place-items-center">
    <input
      type="checkbox"
      class="peer sr-only"
      bind:checked
      onchange={submitOnChange ? (e) => e.currentTarget.form?.requestSubmit() : undefined}
      {...rest}
    />
    <span
      class="grid h-6 w-6 place-items-center rounded-md border bg-card peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent peer-disabled:opacity-50 {checked
        ? 'border-accent'
        : 'border-line'}"
      aria-hidden="true"
    >
      {#if checked}<Icon name="check" size={18} class="text-accent" />{/if}
    </span>
  </span>
  {#if label}<span class="text-[14px] text-ink">{label}</span>{/if}
</label>
