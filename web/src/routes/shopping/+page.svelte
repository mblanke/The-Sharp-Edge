<script lang="ts">
  import { onMount } from 'svelte';
  import { enhance } from '$app/forms';
  import { replaceState } from '$app/navigation';
  import type { PageData } from './$types';
  import type { ShoppingItem } from '$lib/types';
  import { notify } from '$lib/toast';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Checkbox from '$lib/components/ui/Checkbox.svelte';
  import Textarea from '$lib/components/ui/Textarea.svelte';

  let { data }: { data: PageData } = $props();

  // Ticks are optimistic: the box flips on tap and rolls back if the server says no.
  // Waiting a round-trip per item made a 30-line list feel broken in a shop.
  let overrides = $state<Record<string, boolean>>({});
  $effect(() => {
    data.items; // a fresh load is the truth again
    overrides = {};
  });
  const items = $derived(
    data.items.map((i) => (i.id in overrides ? { ...i, checked: overrides[i.id] } : i))
  );

  // The API returns the list already in walking order (fresh edges first, frozen
  // last), so grouping is just "start a new heading when the aisle changes" — no
  // copy of the aisle table on this side.
  let groups = $derived(
    items.reduce<{ aisle: string; items: ShoppingItem[] }[]>((acc, item) => {
      const last = acc[acc.length - 1];
      if (last && last.aisle === item.aisle) last.items.push(item);
      else acc.push({ aisle: item.aisle, items: [item] });
      return acc;
    }, [])
  );

  let remaining = $derived(items.filter((i) => !i.checked).length);
  let ticked = $derived(items.length - remaining);
  let copied = $state(false);
  let showText = $state(false);
  let confirmClear = $state(false);
  let clearing = $state(false);

  onMount(() => {
    // arriving from "add week to list" on the plan page
    const url = new URL(location.href);
    if (url.searchParams.get('from') === 'plan') {
      notify.ok('The week is on the list');
      url.searchParams.delete('from');
      replaceState(url, {});
    }
  });

  async function copyList() {
    try {
      if (!navigator.clipboard) throw new Error('no clipboard');
      await navigator.clipboard.writeText(data.text);
      copied = true;
      setTimeout(() => (copied = false), 2000);
    } catch {
      // http over the tailnet has no clipboard API: show the text to select by hand
      showText = true;
    }
  }

  async function shareList() {
    try {
      await navigator.share({ title: 'Shopping list', text: data.text });
    } catch {
      // cancelled or unsupported — nothing to report
    }
  }
  const canShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function';
</script>

<svelte:head><title>Shopping list — The Sharp Edge</title></svelte:head>

<section class="pt-6">
  <div class="flex items-baseline justify-between">
    <h2 class="font-display text-display text-ink">Shopping list</h2>
    <span class="qty text-[12px] text-faint" aria-live="polite">{remaining} to buy</span>
  </div>

  {#if items.length === 0}
    <div class="mt-8 text-center" data-testid="empty-list">
      <p class="font-display text-title text-ink">Nothing to buy.</p>
      <p class="mx-auto mt-2 max-w-[40ch] text-[14.5px] text-faint">
        Open a recipe and add it, or plan a week — quantities merge into any line already here.
      </p>
      <div class="mt-4 flex flex-wrap justify-center gap-2">
        <Button variant="primary" href="/">recipes</Button>
        <Button variant="outline" href="/plan">plan a week</Button>
      </div>
    </div>
  {:else}
    <div class="mt-3 flex flex-wrap gap-2">
      <Button variant="outline" icon={copied ? 'check' : 'list'} onclick={copyList}>
        {copied ? 'Copied' : 'Copy for Notes / AnyList'}
      </Button>
      {#if canShare}
        <Button variant="outline" icon="share" onclick={shareList}>Share</Button>
      {/if}
      {#if ticked > 0}
        {#if confirmClear}
          <form
            method="POST"
            action="?/clear"
            use:enhance={() => {
              clearing = true;
              return async ({ result, update }) => {
                await update();
                clearing = false;
                confirmClear = false;
                if (result.type === 'success') notify.ok(`Cleared ${ticked} ticked ${ticked === 1 ? 'item' : 'items'}`);
                else notify.error('Could not clear the list — is the server reachable?');
              };
            }}
          >
            <input type="hidden" name="scope" value="checked" />
            <Button type="submit" variant="primary" tone="accent" loading={clearing} data-testid="clear-confirm">
              {clearing ? 'clearing…' : `remove ${ticked} ticked`}
            </Button>
          </form>
          <Button variant="outline" tone="quiet" onclick={() => (confirmClear = false)}>keep</Button>
        {:else}
          <Button variant="outline" onclick={() => (confirmClear = true)}>Clear what's ticked</Button>
        {/if}
      {/if}
    </div>

    {#if showText}
      <Card size="sm" class="mt-3">
        <p class="mb-1 font-mono text-[10.5px] text-faint uppercase tracking-widest">
          copy needs https — select the text instead
        </p>
        <Textarea
          readonly
          rows={8}
          value={data.text}
          class="qty border-0 bg-transparent px-0 text-[13px]"
          onfocus={(e) => e.currentTarget.select()}
        />
      </Card>
    {/if}

    <!-- aisles flow into two columns on an iPad (`wide` asks the shell for the width);
         an aisle never splits across them -->
    <div class="wide min-[900px]:columns-2 min-[900px]:gap-x-12" data-testid="aisles">
      {#each groups as group (group.aisle)}
        <div class="break-inside-avoid pt-7" data-testid="aisle">
          <h3 class="font-mono text-label text-accent uppercase">{group.aisle}</h3>
          <ul class="mt-2 list-none divide-y divide-line p-0">
            {#each group.items as item (item.id)}
              <li class="flex items-start gap-1 py-2">
                <form
                  method="POST"
                  action="?/toggle"
                  use:enhance={() => {
                    const next = !item.checked;
                    overrides = { ...overrides, [item.id]: next };
                    return async ({ result }) => {
                      // no update(): the optimistic tick already shows the state; a reload
                      // from the server here would flicker every other row
                      if (result.type !== 'success') {
                        overrides = { ...overrides, [item.id]: !next };
                        notify.error('Could not save the tick — is the server reachable?');
                      }
                    };
                  }}
                >
                  <input type="hidden" name="id" value={item.id} />
                  <input type="hidden" name="checked" value={String(!item.checked)} />
                  <Checkbox
                    checked={item.checked}
                    submitOnChange
                    aria-label={item.checked ? `Untick ${item.name}` : `Tick ${item.name}`}
                  />
                </form>
                <div class="min-w-0 flex-1 pt-2" class:opacity-45={item.checked}>
                  <div class="flex flex-wrap items-baseline gap-2">
                    <span class="qty text-[14px]">{item.display}</span>
                    <span class="text-body text-ink" class:line-through={item.checked}>{item.name}</span>
                  </div>
                  {#if item.check_gluten}
                    <p class="mt-1 font-mono text-[11px] text-accent">check the label for gluten</p>
                  {/if}
                  {#if item.recipes.length}
                    <p class="mt-1 text-[12px] text-faint">for {item.recipes.join(', ')}</p>
                  {/if}
                </div>
              </li>
            {/each}
          </ul>
        </div>
      {/each}
    </div>
  {/if}
</section>
