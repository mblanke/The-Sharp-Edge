<script lang="ts">
  import { enhance } from '$app/forms';
  import { goto, invalidateAll } from '$app/navigation';
  import type { PlanEntry } from '$lib/api';
  import { notify } from '$lib/toast';
  import Icon from '$lib/components/ui/Icon.svelte';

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

  const labelCls = 'font-mono-label text-[10.5px] uppercase tracking-widest';
</script>

<svelte:head>
  <title>Meal plan — The Sharp Edge</title>
</svelte:head>

<section class="pt-7 pb-16">
  <div class={labelCls} style="color: var(--accent)">Week of</div>
  <div class="mt-1 flex items-center gap-3">
    <h2 class="font-display text-[clamp(24px,5.6vw,32px)] leading-tight">
      {new Date(`${plan.week}T00:00:00`).toLocaleDateString('en-CA', { month: 'long', day: 'numeric' })}
    </h2>
    <div class="ml-auto flex gap-1">
      <button aria-label="Previous week" class="grid h-11 w-11 place-items-center rounded-xl border disabled:opacity-50" style="border-color: var(--line); color: var(--ink-accent)" disabled={shifting} onclick={() => shiftWeek(-1)}><Icon name="arrow-left" /></button>
      <button aria-label="Next week" class="grid h-11 w-11 place-items-center rounded-xl border disabled:opacity-50" style="border-color: var(--line); color: var(--ink-accent)" disabled={shifting} onclick={() => shiftWeek(1)}><Icon name="arrow-right" /></button>
    </div>
  </div>

  {#if form?.message}
    <p class="mt-3 rounded-lg border px-3 py-2 text-[13.5px]" style="border-color: var(--accent); color: var(--accent); background: var(--accent-wash)">
      {form.message}
    </p>
  {/if}

  <!-- week grid -->
  <div class="mt-5 grid gap-2">
    {#each days as day (iso(day))}
      {@const dayEntries = plan.entries.filter((e) => e.date === iso(day))}
      <div class="rounded-2xl border p-3" style="border-color: var(--line); background: var(--card)">
        <div class="flex items-baseline gap-2">
          <div class={labelCls} style="color: var(--primary)">{dayLabel(day)}</div>
          {#if dayEntries.length >= 2}
            <a
              href="/cook-together?slugs={dayEntries.map((e) => e.recipe_slug).join(',')}"
              class="{labelCls} ml-auto inline-flex items-center gap-1 no-underline"
              style="color: var(--accent)"
            >
              cook together <Icon name="arrow-right" size={12} />
            </a>
          {/if}
        </div>
        <div class="mt-1.5 grid gap-1.5">
          {#each MEALS as meal (meal)}
            {@const entry = entryFor(day, meal)}
            {#if entry}
              <div class="flex min-h-[44px] items-center gap-2 rounded-xl px-3 py-1.5" style="background: var(--paper)">
                <span class="{labelCls} w-[4.6rem] shrink-0" style="color: var(--faint)">{meal}</span>
                <a href="/r/{entry.recipe_slug}" class="min-w-0 flex-1 truncate text-[14.5px] no-underline" style="color: var(--ink-accent)">
                  {entry.recipe_title}
                </a>
                <span class="qty text-[12px]" style="color: var(--faint)">×{entry.scaled_yield}</span>
                {#if entry.gf}
                  <span class="font-mono-label rounded-full px-2 py-0.5 text-[9.5px] uppercase" style="background: var(--primary); color: var(--off-white)">GF</span>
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
                  <button
                    aria-label="Remove {entry.recipe_title}"
                    class="grid h-11 w-11 place-items-center rounded-lg disabled:opacity-50"
                    style="color: var(--accent)"
                    disabled={pending === entry.id}
                  >
                    <Icon name="x" size={16} />
                  </button>
                </form>
              </div>
            {:else if pending === `${iso(day)}:${meal}`}
              <div class="flex min-h-[44px] items-center gap-2 rounded-xl px-3 py-1.5" style="background: var(--paper)">
                <span class="{labelCls} w-[4.6rem] shrink-0" style="color: var(--faint)">{meal}</span>
                <span class="text-[14.5px]" style="color: var(--faint)">adding…</span>
              </div>
            {:else if meal === 'dinner' || picker?.date === iso(day)}
              <button
                class="font-mono-label flex min-h-[44px] items-center gap-2 rounded-xl border border-dashed px-3 text-[11px] uppercase tracking-widest"
                style="border-color: var(--line); color: var(--faint)"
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
              class="{labelCls} justify-self-start px-3 py-1"
              style="color: var(--faint)"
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
          <div class="mt-2 max-h-[40vh] overflow-y-auto rounded-xl border p-2" style="border-color: var(--primary); background: var(--paper)">
            <div class="{labelCls} px-2 pb-1" style="color: var(--accent)">
              add to {picker.meal} · {dayLabel(day)}
            </div>
            <!-- svelte-ignore a11y_autofocus -->
            <input
              type="search"
              bind:value={pickerQuery}
              placeholder="find a recipe…"
              aria-label="Find a recipe to add"
              autofocus
              class="mb-1 min-h-[44px] w-full rounded-lg border px-3 text-[14px]"
              style="border-color: var(--line); background: var(--card); color: var(--ink)"
            />
            {#if pickable.length === 0}
              <p class="px-2 py-3 text-[13px]" style="color: var(--faint)">No recipe matches “{pickerQuery}”.</p>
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
                <button class="flex min-h-[44px] w-full items-center gap-2 rounded-lg px-2 text-left text-[14px] hover:bg-[var(--card)] disabled:opacity-50" disabled={pending === slot}>
                  <span class="min-w-0 flex-1 truncate">{r.title}</span>
                  {#if r.gf}
                    <span class="font-mono-label rounded-full px-2 py-0.5 text-[9.5px] uppercase" style="background: var(--primary); color: var(--off-white)">GF</span>
                  {/if}
                </button>
              </form>
            {/each}
          </div>
        {/if}
      </div>
    {/each}
  </div>

  <!-- shopping hand-off: one running list, shared with the iPad app -->
  <div class="mt-8 flex items-center justify-between border-b pb-1" style="border-color: var(--line)">
    <h3 class="font-mono-label text-xs uppercase tracking-widest" style="color: var(--primary)">
      Shopping
    </h3>
    <div class="flex items-center gap-2">
      <a
        href="/shopping"
        class="font-mono-label min-h-[44px] rounded-full border px-4 py-2.5 text-[11px] uppercase tracking-widest no-underline"
        style="border-color: var(--line); color: var(--ink-accent)"
      >
        open the list
      </a>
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
        <button
          class="font-mono-label min-h-[44px] rounded-full px-5 text-[11px] uppercase tracking-widest disabled:opacity-60"
          style="background: var(--primary-deep); color: var(--off-white)"
          disabled={pending === 'generate' || plan.entries.length === 0}
          data-testid="generate-list"
        >
          {pending === 'generate' ? 'adding…' : 'add week to list'}
        </button>
      </form>
    </div>
  </div>
  <p class="mt-2 text-[12.5px]" style="color: var(--faint)">
    Adds every planned recipe at its scale to the running list — quantities merge into
    existing lines, and the same list shows up in the iPad app.
  </p>
</section>
