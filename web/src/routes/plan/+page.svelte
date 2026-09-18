<script lang="ts">
  import { enhance } from '$app/forms';
  import { goto, invalidateAll } from '$app/navigation';
  import type { PlanEntry } from '$lib/api';
  import { notify } from '$lib/toast';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import Input from '$lib/components/ui/Input.svelte';

  let { data, form } = $props();

  const plan = $derived(data.plan);
  const recipes = $derived(data.recipes);

  const MEALS = ['breakfast', 'lunch', 'dinner'] as const;
  const DAY_MS = 86_400_000;

  const days = $derived(
    Array.from({ length: 7 }, (_, i) => {
      const d = new Date(`${plan.week}T00:00:00`);
      return new Date(d.getTime() + i * DAY_MS);
    })
  );

  // local calendar date, never toISOString(): west of UTC a local midnight is the
  // previous day in UTC, which put every dinner on the wrong weekday
  function iso(d: Date): string {
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${d.getFullYear()}-${m}-${day}`;
  }
  function dayLabel(d: Date): string {
    return d.toLocaleDateString('en-CA', { weekday: 'short', month: 'short', day: 'numeric' });
  }
  function entryFor(d: Date, meal: string): PlanEntry | undefined {
    return plan.entries.find((e) => e.date === iso(d) && e.meal === meal);
  }
  let shifting = $state(false);
  async function shiftWeek(delta: number) {
    const monday = new Date(`${plan.week}T00:00:00`);
    const next = new Date(monday.getTime() + delta * 7 * DAY_MS);
    shifting = true;
    await goto(`/plan?week=${iso(next)}`, { invalidateAll: true });
    shifting = false;
  }

  // recipe picker state: which (date, meal) slot is open, plus a filter — a
  // 200-recipe notebook does not fit in a 40vh scroll box
  let picker = $state<{ date: string; meal: string } | null>(null);
  let pickerQuery = $state('');
  const pickable = $derived(
    recipes
      .filter((r) => !r.noscale)
      .filter((r) => !pickerQuery.trim() || r.title.toLowerCase().includes(pickerQuery.trim().toLowerCase()))
  );
  let pending = $state<string | null>(null); // slot or entry id with a request in flight

  /** Re-add a removed entry — the undo behind the toast. */
  async function reAdd(entry: PlanEntry) {
    const body = new FormData();
    body.set('date', entry.date);
    body.set('meal', entry.meal);
    body.set('recipe_slug', entry.recipe_slug);
    body.set('scaled_yield', String(entry.scaled_yield));
    const res = await fetch('?/add', { method: 'POST', body, headers: { 'x-sveltekit-action': 'true' } });
    if (!res.ok) notify.error('Could not put it back — is the server reachable?');
    await invalidateAll();
  }

  const labelCls = 'font-mono text-[10.5px] uppercase tracking-widest';
</script>

<svelte:head>
  <title>Meal plan — The Sharp Edge</title>
</svelte:head>

<section class="pt-7 pb-16">
  <div class="{labelCls} text-accent">Week of</div>
  <div class="mt-1 flex items-center gap-3">
    <h2 class="font-display text-display leading-tight">
      {new Date(`${plan.week}T00:00:00`).toLocaleDateString('en-CA', { month: 'long', day: 'numeric' })}
    </h2>
    <div class="ml-auto flex gap-1">
      <Button
        variant="outline"
        icon="arrow-left"
        aria-label="Previous week"
        disabled={shifting}
        onclick={() => shiftWeek(-1)}
      />
      <Button variant="outline" icon="arrow-right" aria-label="Next week" disabled={shifting} onclick={() => shiftWeek(1)} />
    </div>
  </div>

  {#if form?.message}
    <Card tone="warning" size="sm" class="mt-3 text-[13.5px]">{form.message}</Card>
  {/if}

  <!-- week grid -->
  <div class="mt-5 grid gap-2">
    {#each days as day (iso(day))}
      {@const dayEntries = plan.entries.filter((e) => e.date === iso(day))}
      <Card size="sm">
        <div class="flex items-baseline gap-2">
          <div class="{labelCls} text-primary">{dayLabel(day)}</div>
          {#if dayEntries.length >= 2}
            <a
              href="/cook-together?slugs={dayEntries.map((e) => e.recipe_slug).join(',')}"
              class="{labelCls} ml-auto inline-flex items-center gap-1 text-accent no-underline"
            >
              cook together <Icon name="arrow-right" size={12} />
            </a>
          {/if}
        </div>
        <div class="mt-1.5 grid gap-1.5">
          {#each MEALS as meal (meal)}
            {@const entry = entryFor(day, meal)}
            {#if entry}
              <div class="flex min-h-[44px] items-center gap-2 rounded-field bg-paper px-3 py-1.5">
                <span class="{labelCls} w-[4.6rem] shrink-0 text-faint">{meal}</span>
                <a href="/r/{entry.recipe_slug}" class="min-w-0 flex-1 truncate text-[14.5px] text-ink-accent no-underline">
                  {entry.recipe_title}
                </a>
                <span class="qty text-[12px] text-faint">×{entry.scaled_yield}</span>
                {#if entry.gf}
                  <span class="rounded-chip bg-primary px-2 py-0.5 font-mono text-[9.5px] text-off-white uppercase">GF</span>
                {/if}
                <form
                  method="POST"
                  action="?/remove"
                  use:enhance={() => {
                    pending = entry.id;
                    const removed = { ...entry };
                    return async ({ result, update }) => {
                      await update();
                      pending = null;
                      if (result.type === 'success') {
                        notify.ok(`Removed ${removed.recipe_title}`, { action: { label: 'undo', run: () => reAdd(removed) } });
                      } else {
                        notify.error('Could not remove it — is the server reachable?');
                      }
                    };
                  }}
                >
                  <input type="hidden" name="entry_id" value={entry.id} />
                  <Button
                    type="submit"
                    variant="ghost"
                    tone="accent"
                    icon="x"
                    aria-label="Remove {entry.recipe_title}"
                    disabled={pending === entry.id}
                  />
                </form>
              </div>
            {:else if pending === `${iso(day)}:${meal}`}
              <div class="flex min-h-[44px] items-center gap-2 rounded-field bg-paper px-3 py-1.5">
                <span class="{labelCls} w-[4.6rem] shrink-0 text-faint">{meal}</span>
                <span class="text-[14.5px] text-faint">adding…</span>
              </div>
            {:else if meal === 'dinner' || picker?.date === iso(day)}
              <button
                class="flex min-h-[44px] items-center gap-2 rounded-field border border-dashed border-line px-3 font-mono text-label text-faint uppercase"
                onclick={() => {
                  picker = picker?.date === iso(day) && picker.meal === meal ? null : { date: iso(day), meal };
                  pickerQuery = '';
                }}
              >
                + {meal}
              </button>
            {/if}
          {/each}
          {#if !picker || picker.date !== iso(day)}
            <button
              class="{labelCls} justify-self-start px-3 py-1 text-faint"
              onclick={() => {
                picker = { date: iso(day), meal: 'breakfast' };
                pickerQuery = '';
              }}
            >
              more meals…
            </button>
          {/if}
        </div>

        {#if picker?.date === iso(day)}
          <div class="mt-2 max-h-[40vh] overflow-y-auto rounded-field border border-primary bg-paper p-2">
            <div class="{labelCls} px-2 pb-1 text-accent">
              add to {picker.meal} · {dayLabel(day)}
            </div>
            <!-- svelte-ignore a11y_autofocus -->
            <Input
              type="search"
              bind:value={pickerQuery}
              placeholder="find a recipe…"
              aria-label="Find a recipe to add"
              autofocus
              class="mb-1 text-[14px]"
            />
            {#if pickable.length === 0}
              <p class="px-2 py-3 text-[13px] text-faint">No recipe matches “{pickerQuery}”.</p>
            {/if}
            {#each pickable as r (r.slug)}
              {@const slot = `${picker.date}:${picker.meal}`}
              <form
                method="POST"
                action="?/add"
                use:enhance={() => {
                  pending = slot;
                  const chosen = picker;
                  picker = null;
                  return async ({ result, update }) => {
                    await update();
                    pending = null;
                    if (result.type !== 'success') {
                      picker = chosen;
                      notify.error(`Could not add ${r.title} — is the server reachable?`);
                    }
                  };
                }}
              >
                <input type="hidden" name="date" value={picker.date} />
                <input type="hidden" name="meal" value={picker.meal} />
                <input type="hidden" name="recipe_slug" value={r.slug} />
                <button
                  class="flex min-h-[44px] w-full items-center gap-2 rounded-field px-2 text-left text-[14px] hover:bg-card disabled:opacity-50"
                  disabled={pending === slot}
                >
                  <span class="min-w-0 flex-1 truncate">{r.title}</span>
                  {#if r.gf}
                    <span class="rounded-chip bg-primary px-2 py-0.5 font-mono text-[9.5px] text-off-white uppercase">GF</span>
                  {/if}
                </button>
              </form>
            {/each}
          </div>
        {/if}
      </Card>
    {/each}
  </div>

  <!-- shopping hand-off: one running list, shared with the iPad app -->
  <div class="mt-8 flex flex-wrap items-center justify-between gap-2 border-b border-line pb-1">
    <h3 class="font-mono text-label text-primary uppercase">Shopping</h3>
    <div class="flex items-center gap-2">
      <Button variant="outline" icon="cart" href="/shopping">open the list</Button>
      <form
        method="POST"
        action="?/generate"
        use:enhance={() => {
          pending = 'generate';
          return async ({ result, update }) => {
            await update();
            pending = null;
            if (result.type === 'failure' || result.type === 'error') notify.error('Could not add the week to the list.');
          };
        }}
      >
        <input type="hidden" name="week" value={plan.week} />
        <Button
          type="submit"
          variant="primary"
          loading={pending === 'generate'}
          disabled={plan.entries.length === 0}
          data-testid="generate-list"
        >
          {pending === 'generate' ? 'adding…' : 'add week to list'}
        </Button>
      </form>
    </div>
  </div>
  <p class="mt-2 text-[12.5px] text-faint">
    Adds every planned recipe at its scale to the running list — quantities merge into
    existing lines, and the same list shows up in the iPad app.
  </p>
</section>
