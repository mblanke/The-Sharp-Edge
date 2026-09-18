<script lang="ts">
  import type { Snippet } from 'svelte';

  /** A labelled control: eyebrow label, the control (the slot), hint and error.
   *
   *  The control keeps its own markup — a page passes an Input, a Select, or a plain
   *  element. This wires the three parts to it: `for`/`id` so the label names it, and
   *  `aria-describedby` (plus `aria-invalid`) so the hint and the error are read as
   *  description rather than swallowed into the name. `as="div"` for a group of
   *  controls — then `label` names the group. */
  let {
    label,
    hint = undefined,
    error = undefined,
    as = 'field',
    class: cls = '',
    children
  }: {
    label: string;
    hint?: string;
    error?: string | null;
    as?: 'field' | 'group';
    class?: string;
    children: Snippet;
  } = $props();

  const uid = $props.id();
  const hintId = `${uid}-hint`;
  const errorId = `${uid}-error`;
  let root = $state<HTMLElement | null>(null);
  let controlId = $state<string | undefined>(undefined);

  $effect(() => {
    // re-runs when hint/error appear or go
    void hint;
    void error;
    const control = root?.querySelector<HTMLElement>('input, select, textarea');
    if (!control) return;
    if (!control.id) control.id = `${uid}-control`;
    controlId = control.id;
    const ids = [hint ? hintId : '', error ? errorId : ''].filter(Boolean).join(' ');
    if (ids) control.setAttribute('aria-describedby', ids);
    else control.removeAttribute('aria-describedby');
    if (error) control.setAttribute('aria-invalid', 'true');
    else control.removeAttribute('aria-invalid');
  });
</script>

<div
  bind:this={root}
  class="grid gap-1 {cls}"
  role={as === 'group' ? 'group' : undefined}
  aria-labelledby={as === 'group' ? `${uid}-label` : undefined}
>
  {#if as === 'group'}
    <span id="{uid}-label" class="font-mono text-label text-primary uppercase">{label}</span>
  {:else}
    <label id="{uid}-label" for={controlId} class="font-mono text-label text-primary uppercase">{label}</label>
  {/if}
  {@render children()}
  {#if hint}
    <span id={hintId} class="text-[11.5px] text-faint">{hint}</span>
  {/if}
  {#if error}
    <span id={errorId} class="text-[12px] text-accent" role="alert">{error}</span>
  {/if}
</div>
