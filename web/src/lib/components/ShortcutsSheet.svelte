<script module lang="ts">
  /** `g` then a letter jumps to a section (the nav bar, in order). */
  export const JUMPS: Record<string, { href: string; label: string }> = {
    r: { href: '/', label: 'Recipes' },
    l: { href: '/library', label: 'Library' },
    a: { href: '/ask', label: 'Ask' },
    p: { href: '/plan', label: 'Plan' },
    s: { href: '/shopping', label: 'Shopping list' },
    t: { href: '/table', label: 'Table' },
    k: { href: '/kitchen', label: 'Kitchen' },
    n: { href: '/new', label: 'Add a recipe' }
  };

  /** Whether the sheet is up: cook mode reads it, so its keys stop acting behind the sheet. */
  export const sheet = $state({ open: false });

  /** Typing in a field must never trigger a shortcut. */
  export function isTyping(target: EventTarget | null): boolean {
    const el = target as HTMLElement | null;
    if (!el) return false;
    return ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName) || el.isContentEditable === true;
  }
</script>

<script lang="ts">
  import { goto } from '$app/navigation';
  import Drawer from './ui/Drawer.svelte';

  let { inCookMode = false }: { inCookMode?: boolean } = $props();

  // a pending `g` waits one second for its letter
  let leader = false;
  let leaderTimer: ReturnType<typeof setTimeout> | undefined;

  function onKey(e: KeyboardEvent) {
    if (e.metaKey || e.ctrlKey || e.altKey || isTyping(e.target)) return;
    if (e.key === '?') {
      e.preventDefault();
      sheet.open = !sheet.open;
      return;
    }
    // cook mode owns its single keys (space, t, i, arrows); only `?` reaches it
    if (sheet.open || inCookMode) return;
    if (leader) {
      leader = false;
      clearTimeout(leaderTimer);
      const jump = JUMPS[e.key.toLowerCase()];
      if (jump) {
        e.preventDefault();
        goto(jump.href);
      }
    } else if (e.key === 'g') {
      leader = true;
      leaderTimer = setTimeout(() => (leader = false), 1000);
    }
  }

  const COOK: [string[], string][] = [
    [['→', 'space'], 'next step'],
    [['←'], 'previous step'],
    [['⌘', 'Z'], 'undo a step change'],
    [['T'], 'start or pause the step timer'],
    [['I'], 'all ingredients'],
    [['+', '−'], 'text size'],
    [['Esc'], 'close a sheet, or leave cook mode']
  ];
  const ANYWHERE: [string[], string][] = [
    [['⌘', 'K'], 'find a recipe'],
    [['⌘', 'N'], 'start a new recipe'],
    ...Object.entries(JUMPS).map(([key, j]): [string[], string] => [['g', key], j.label]),
    [['?'], 'this sheet']
  ];
</script>

<svelte:window onkeydown={onKey} />

{#snippet keys(rows: [string[], string][])}
  <dl class="mt-2 grid grid-cols-[auto_1fr] items-baseline gap-x-4 gap-y-1.5 text-[14px] text-ink">
    {#each rows as [combo, what] (what)}
      <dt class="flex gap-1">
        {#each combo as k (k)}
          <kbd class="qty min-w-[1.75rem] rounded-md border border-line bg-paper px-1.5 py-0.5 text-center text-[12px]"
            >{k}</kbd
          >
        {/each}
      </dt>
      <dd>{what}</dd>
    {/each}
  </dl>
{/snippet}

<Drawer bind:open={sheet.open} side="right" title="Keyboard" data-testid="shortcuts">
  <h4 class="mt-4 font-mono text-label text-accent uppercase">Anywhere</h4>
  {@render keys(ANYWHERE)}
  <h4 class="mt-6 font-mono text-label text-accent uppercase">Cook mode</h4>
  {@render keys(COOK)}
</Drawer>
