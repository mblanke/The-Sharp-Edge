<script lang="ts">
  import { onMount } from 'svelte';
  import { replaceState } from '$app/navigation';
  import { categoryRank } from '$lib/types';
  import type { RecipeCard } from '$lib/types';
  import { readRecent, type RecentRecipe } from '$lib/prefs';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Chip from '$lib/components/ui/Chip.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Skeleton from '$lib/components/ui/Skeleton.svelte';
  import Tile from '$lib/components/ui/Tile.svelte';

  let { data } = $props();

  let gfOnly = $state(false);
  let tagFilter = $state<string | null>(null);

  // "what can I make?" — server search across titles, ingredients, and tags.
  // The query lives in the URL (?q=) so back, refresh and a shared link keep it.
  let search = $state('');
  let searchHits = $state<string[] | null>(null); // matching slugs; null = no search
  let searching = $state(false);
  let searchError = $state(false);
  let searchTimer: ReturnType<typeof setTimeout> | undefined;
  let searchSeq = 0;
  let searchEl = $state<HTMLInputElement | null>(null);

  let wantFocus = $state(false);
  $effect(() => {
    if (wantFocus && searchEl) {
      searchEl.focus();
      wantFocus = false;
    }
  });

  let recent = $state<RecentRecipe[]>([]);
  onMount(() => {
    const url = new URL(location.href);
    const q = url.searchParams.get('q') ?? '';
    if (q) {
      search = q;
      runSearch(q, 0);
    }
    if (url.searchParams.get('focus')) {
      // ⌘K from another page lands here; the box may not be bound yet, so ask for
      // the focus and let the effect below give it when the element exists
      wantFocus = true;
      url.searchParams.delete('focus');
      replaceState(url, {});
    }
    // only recipes that still exist — a renamed or drafted one drops out quietly
    const live = new Set(data.recipes.map((r: RecipeCard) => r.slug));
    recent = readRecent().filter((r) => live.has(r.slug)).slice(0, 6);
  });

  function syncUrl(term: string) {
    try {
      const url = new URL(location.href);
      if (term) url.searchParams.set('q', term);
      else url.searchParams.delete('q');
      replaceState(url, {});
    } catch {
      // not navigable yet
    }
  }

  function runSearch(value: string, delayMs = 250) {
    clearTimeout(searchTimer);
    const term = value.trim();
    syncUrl(term);
    if (term.length < 2) {
      searchHits = null;
      searching = false;
      searchError = false;
      return;
    }
    searching = true;
    const seq = ++searchSeq;
    searchTimer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/recipes?q=${encodeURIComponent(term)}`);
        if (seq !== searchSeq) return; // a newer keystroke owns the result
        if (!res.ok) throw new Error(String(res.status));
        searchHits = (await res.json()).map((r: RecipeCard) => r.slug);
        searchError = false;
      } catch {
        if (seq !== searchSeq) return;
        // offline or API down: fall back to a local title match rather than
        // showing the whole list as if everything matched
        const t = term.toLowerCase();
        searchHits = data.recipes.filter((r: RecipeCard) => r.title.toLowerCase().includes(t)).map((r) => r.slug);
        searchError = true;
      } finally {
        if (seq === searchSeq) searching = false;
      }
    }, delayMs);
  }

  function clearSearch() {
    search = '';
    runSearch('', 0);
    searchEl?.focus();
  }

  // ⌘K / Ctrl+K from anywhere on the page focuses the search box
  function onKey(e: KeyboardEvent) {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      searchEl?.focus();
      searchEl?.select();
    }
  }

  const visible = $derived(
    (gfOnly ? data.recipes.filter((r: RecipeCard) => r.gf) : data.recipes)
      .filter((r: RecipeCard) => !tagFilter || r.tags?.includes(tagFilter))
      .filter((r: RecipeCard) => searchHits === null || searchHits.includes(r.slug))
  );

  const categories = $derived(
    [...new Set(visible.map((r: RecipeCard) => r.category))].sort(
      (a, b) => categoryRank(a) - categoryRank(b)
    )
  );

  const byCategory = $derived(
    new Map(categories.map((c) => [c, visible.filter((r: RecipeCard) => r.category === c)]))
  );

  const filtered = $derived(searchHits !== null || gfOnly || tagFilter !== null);
  // the very first search (a ?q= link or a reload) has nothing to show yet; later
  // keystrokes keep the previous list on screen rather than flashing a skeleton
  const initialSearch = $derived(searching && searchHits === null);
</script>

<svelte:head>
  <title>The Sharp Edge — Recipe Master</title>
</svelte:head>

<svelte:window onkeydown={onKey} />

<search class="relative pt-5">
  <Input
    type="search"
    shape="chip"
    bind:value={search}
    bind:el={searchEl}
    oninput={() => runSearch(search)}
    placeholder="what can I make? — search titles, ingredients, tags…"
    aria-label="Search recipes"
    aria-keyshortcuts="Meta+K Control+K"
    class="min-h-[48px] pr-14"
  />
  {#if search}
    <span class="absolute top-5 right-1">
      <Button variant="ghost" tone="quiet" icon="x" aria-label="Clear search" onclick={clearSearch} class="min-h-[48px]" />
    </span>
  {/if}
</search>

<p class="qty mt-1.5 min-h-[18px] text-[11.5px] text-faint" aria-live="polite">
  {#if searching}
    searching…
  {:else if searchError}
    <span class="text-accent">server unreachable — matching titles only</span>
  {:else if searchHits !== null}
    {visible.length} {visible.length === 1 ? 'recipe' : 'recipes'} for “{search.trim()}”
  {/if}
</p>

<nav aria-label="Filters" class="flex flex-wrap items-center gap-2 pt-3">
  <span class="mr-1 font-mono text-label text-faint uppercase">Show</span>
  <Chip selected={!gfOnly} onclick={() => (gfOnly = false)}>All</Chip>
  <Chip selected={gfOnly} onclick={() => (gfOnly = true)}>GF only</Chip>
  {#if tagFilter}
    <Chip tone="accent" selected onclick={() => (tagFilter = null)}>
      tag: {tagFilter} <Icon name="x" size={14} />
    </Chip>
  {/if}
</nav>

<nav aria-label="Categories" class="flex flex-wrap gap-2 pt-5">
  {#each categories as cat (cat)}
    <Chip href="#cat-{cat}" aria-current={undefined}>{cat}</Chip>
  {/each}
</nav>

{#if data.drafts && !filtered}
  <div class="pt-5">
    <Chip href="/drafts" tone="accent" selected icon="edit" data-testid="drafts-link">
      {data.drafts} {data.drafts === 1 ? 'draft' : 'drafts'} to review
    </Chip>
  </div>
{/if}

{#if recent.length && !filtered}
  <nav aria-label="Recently viewed" class="pt-5" data-testid="recent">
    <span class="font-mono text-label text-faint uppercase">Recently viewed</span>
    <div class="mt-2 flex gap-2 overflow-x-auto pb-1 [scrollbar-width:none]">
      {#each recent as r (r.slug)}
        <Card href="/r/{r.slug}" size="sm" class="flex max-w-[18rem] shrink-0 items-center gap-3">
          <span class="h-8 w-12 shrink-0 overflow-hidden rounded-[6px]"><Tile slug={r.slug} /></span>
          <span class="font-display truncate text-body text-ink">{r.title}</span>
        </Card>
      {/each}
    </div>
  </nav>
{/if}

<main>
  {#if data.unavailable}
    <Card tone="accent" class="mt-10 p-6 text-center" data-testid="api-down">
      <p class="font-display text-title text-ink">The server is not answering.</p>
      <p class="mt-2 text-[14px] text-faint">
        Recipes you have opened before still cook offline — scan a card or use the address bar.
      </p>
      <div class="mt-4">
        <Button onclick={() => location.reload()}>try again</Button>
      </div>
    </Card>
  {:else if data.recipes.length === 0}
    <div class="mt-10 text-center" data-testid="empty-notebook">
      <p class="font-display text-title text-ink">An empty notebook.</p>
      <p class="mt-2 text-[14px] text-faint">Add the first recipe — typed, dictated, or photographed.</p>
      <div class="mt-4">
        <Button variant="primary" href="/new">+ add a recipe</Button>
      </div>
    </div>
  {:else if initialSearch}
    <div class="mt-9" aria-hidden="true">
      <Skeleton class="h-4 w-24" />
      <div class="mt-3">
        <Skeleton lines={4} class="h-12" />
      </div>
    </div>
  {:else if visible.length === 0 && filtered && !searching}
    <div class="mt-10 text-center" data-testid="no-results">
      <p class="font-display text-title text-ink">Nothing matches.</p>
      <p class="mt-2 text-[14px] text-faint">
        {#if searchHits !== null}No recipe mentions “{search.trim()}”.{/if}
        {#if gfOnly} Try showing all, not just GF.{/if}
        {#if tagFilter} Or drop the tag.{/if}
      </p>
      <div class="mt-4 flex flex-wrap justify-center gap-2">
        {#if searchHits !== null}
          <Button onclick={clearSearch}>clear search</Button>
        {/if}
        {#if gfOnly}
          <Button onclick={() => (gfOnly = false)}>show all</Button>
        {/if}
        {#if tagFilter}
          <Button onclick={() => (tagFilter = null)}>drop tag</Button>
        {/if}
      </div>
    </div>
  {/if}

  {#if !initialSearch}
    {#each categories as cat (cat)}
      <section id="cat-{cat}" class="mt-9 scroll-mt-4 border-l-2 border-primary pl-3">
        <h2 class="sticky top-0 z-10 border-b border-line bg-paper pt-1 pb-1 font-mono text-label text-primary uppercase">
          {cat}
        </h2>
        <ul class="mt-2 list-none p-0">
          {#each byCategory.get(cat) ?? [] as r (r.slug)}
            <li class="flex min-h-[52px] flex-wrap items-center gap-x-3 border-b border-dashed border-line">
              <a href="/r/{r.slug}" class="min-w-0 flex-1 py-3 no-underline">
                <span class="font-display text-lg leading-tight text-ink">{r.title}</span>
                {#if r.meta}
                  <span class="block text-[13px] text-faint">{r.meta}</span>
                {/if}
              </a>
              <span class="flex shrink-0 items-center gap-2">
                {#each r.tags ?? [] as tag (tag)}
                  <span class="hidden sm:inline-flex">
                    <Chip
                      size="sm"
                      tone="accent"
                      selected={tagFilter === tag}
                      onclick={() => (tagFilter = tagFilter === tag ? null : tag)}
                    >
                      {tag}
                    </Chip>
                  </span>
                {/each}
                {#if r.gf}
                  <span class="rounded-chip bg-primary px-2.5 py-1 font-mono text-[10.5px] text-off-white uppercase tracking-widest">
                    GF
                  </span>
                {/if}
              </span>
              {#if r.tags?.length}
                <!-- tags are reachable on a phone too: a row under the title, tap to filter -->
                <span class="flex basis-full flex-wrap gap-1.5 pb-2 sm:hidden">
                  {#each r.tags.slice(0, 3) as tag (tag)}
                    <Chip
                      size="sm"
                      tone="accent"
                      selected={tagFilter === tag}
                      onclick={() => (tagFilter = tagFilter === tag ? null : tag)}
                    >
                      {tag}
                    </Chip>
                  {/each}
                </span>
              {/if}
            </li>
          {/each}
        </ul>
      </section>
    {/each}
  {/if}
</main>
