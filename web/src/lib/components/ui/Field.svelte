<script lang="ts">
  import type { Snippet } from 'svelte';

  /** A labelled control: eyebrow label, the control (slot), hint and error. The
   *  wrapper is a <label>, so the control is named without an id; the hint and error
   *  are wired to it through `aria-describedby` (and `aria-invalid`) on mount and on
   *  every change, so a page never has to thread ids by hand. `as="div"` for a group
   *  of controls (a checkbox row, a pair of inputs) — then `label` is the group name. */
  let {
    label,
    hint = undefined,
    error = undefined,
    as = 'label',
    class: cls = '',
    children
  }: {
    label: string;
    hint?: string;
    error?: string | null;
    as?: 'label' | 'div';
    class?: string;
    children: Snippet;
  } = $props();

  const uid = $props.id();
  const hintId = `${uid}-hint`;
  const errorId = `${uid}-error`;
  let root = $state<HTMLElement | null>(null);

  $effect(() => {
    const control = root?.querySelector<HTMLElement>('input, select, textarea');
    if (!control) return;
    const ids = [hint ? hintId : '', error ? errorId : ''].filter(Boolean).join(' ');
    if (ids) control.setAttribute('aria-describedby', ids);
    else control.removeAttribute('aria-describedby');
    if (error) control.setAttribute('aria-invalid', 'true');
    else control.removeAttribute('aria-invalid');
  });
</script>

<svelte:element
  this={as}
  bind:this={root}
  class="grid gap-1 {cls}"
  role={as === 'div' ? 'group' : undefined}
  aria-labelledby={as === 'div' ? `${uid}-label` : undefined}
>
  <span id="{uid}-label" class="font-mono text-label uppercase text-primary">{label}</span>
  {@render children()}
  {#if hint}
    <span id={hintId} class="text-[11.5px] text-faint">{hint}</span>
  {/if}
  {#if error}
    <span id={errorId} class="text-[12px] text-accent" role="alert">{error}</span>
  {/if}
</svelte:element>
