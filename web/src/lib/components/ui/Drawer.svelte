<script lang="ts">
  import { tick } from 'svelte';
  import type { Snippet } from 'svelte';
  import { scrim, slide } from '$lib/motion';
  import Button from './Button.svelte';

  /** A sheet. Slides up from the bottom (or in from the right) behind the scrim, on
   *  the `slide` verb; a dialog: it takes focus, keeps Tab inside, closes on Escape
   *  and on the scrim, and gives focus back where it came from. */
  let {
    open = $bindable(false),
    title,
    side = 'bottom',
    onclose = undefined,
    class: cls = '',
    children,
    actions = undefined,
    ...rest
  }: {
    open?: boolean;
    title: string;
    side?: 'bottom' | 'right';
    onclose?: () => void;
    class?: string;
    children: Snippet;
    /** extra controls in the header, before "close" */
    actions?: Snippet;
    'data-testid'?: string;
  } = $props();

  const uid = $props.id();
  let panel = $state<HTMLDivElement | null>(null);
  let returnTo: HTMLElement | null = null;

  export function close() {
    if (!open) return;
    open = false;
    onclose?.();
  }

  $effect(() => {
    if (open) {
      returnTo = document.activeElement as HTMLElement | null;
      void tick().then(() => panel?.focus());
    } else if (returnTo) {
      returnTo.focus?.();
      returnTo = null;
    }
  });

  const FOCUSABLE =
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

  function onKey(e: KeyboardEvent) {
    if (e.key === 'Escape') {
      e.stopPropagation(); // the page behind must not also act on it (cook mode exits on Escape)
      e.preventDefault();
      close();
      return;
    }
    if (e.key !== 'Tab' || !panel) return;
    const items = [...panel.querySelectorAll<HTMLElement>(FOCUSABLE)];
    if (!items.length) {
      e.preventDefault();
      return;
    }
    const first = items[0];
    const last = items[items.length - 1];
    const current = document.activeElement;
    if (e.shiftKey && (current === first || current === panel)) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && current === last) {
      e.preventDefault();
      first.focus();
    }
  }
</script>

{#if open}
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
  <div
    class="fixed inset-0 z-[65] bg-[var(--scrim)]"
    transition:scrim
    onclick={close}
    data-testid={rest['data-testid']}
  >
    <div
      class="absolute overflow-y-auto border-line bg-card outline-none {side === 'right'
        ? 'inset-y-0 right-0 w-[min(28rem,90vw)] border-l p-5 pt-[max(env(safe-area-inset-top),20px)] pb-[max(env(safe-area-inset-bottom),20px)]'
        : 'inset-x-0 bottom-0 max-h-[80%] rounded-t-3xl border-t p-5 pb-[max(env(safe-area-inset-bottom),20px)]'} {cls}"
      role="dialog"
      aria-modal="true"
      aria-labelledby="{uid}-title"
      tabindex="-1"
      bind:this={panel}
      transition:slide={{ axis: side === 'right' ? 'x' : 'y' }}
      onclick={(e) => e.stopPropagation()}
      onkeydown={onKey}
    >
      <div class="flex items-center justify-between gap-2 border-b border-line pb-2">
        <h3 id="{uid}-title" class="font-mono text-label uppercase text-primary">{title}</h3>
        <span class="flex items-center gap-2">
          {#if actions}{@render actions()}{/if}
          <Button variant="outline" tone="quiet" onclick={close}>close</Button>
        </span>
      </div>
      {@render children()}
    </div>
  </div>
{/if}
