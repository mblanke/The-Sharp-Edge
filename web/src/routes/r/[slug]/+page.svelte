<script lang="ts">
  import { onMount } from 'svelte';
  import { enhance } from '$app/forms';
  import { gfRisks, scanned } from '$lib/gf';
  import { bakersPercent, gramsDisplay } from '$lib/density';
  import { forConstraints } from '$lib/substitutions';
  import { notify } from '$lib/toast';
  import { convertDisplay, scaledDisplay, UNIT_SYSTEMS, type UnitSystem } from '$lib/scaling';
  import { recordRecent } from '$lib/prefs';
  import { rippleDelays, rippleHold, settle } from '$lib/motion';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Chip from '$lib/components/ui/Chip.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import type { Ingredient } from '$lib/types';

  let { data, form } = $props();

  let illuminating = $state(false);
  let adding = $state(false);
  let added = $state(false);
  let openNote = $state<number | null>(null); // step_index of the expanded margin note
  const notesByStep = $derived(new Map(data.annotations.map((a) => [a.step_index, a])));

  const recipe = $derived(data.recipe);

  // Version switcher — null shows the current version (marinade pattern, §5)
  let selectedVersionId = $state<string | null>(null);
  const shown = $derived(
    data.versions.find((v) => v.id === selectedVersionId) ?? recipe.current_version
  );

  // Reading in English is a lens over the page, never a change to it: the stored
  // recipe keeps the cook's own words, and the quantities shown stay the ones
  // the notebook holds.
  let readEnglish = $state(false);
  let translating = $state(false);
  // Only for the version it was made of. The translation is keyed on `recipe_version_id`
  // server-side — its model says so in as many words — but the page maps it onto `shown`
  // by index, and `shown` follows the version switcher. Reading v1 in English rendered
  // v2's ingredient names against v1's amounts, while the gluten banner correctly named
  // the real ones: a row and its warning disagreeing is worse than no translation.
  const english = $derived(
    shown.id === recipe.current_version.id ? data.english : null
  );
  const shownTitle = $derived(readEnglish && english ? english.title : recipe.title);
  const shownMeta = $derived(readEnglish && english ? english.meta : recipe.meta);
  const shownNotes = $derived(readEnglish && english ? english.notes : shown.notes);

  function ingredientName(index: number, fallback: string): string {
    return readEnglish && english?.ingredients[index]
      ? english.ingredients[index].name
      : fallback;
  }
  function stepText(index: number, fallback: string): string {
    return readEnglish && english?.steps[index] ? english.steps[index].text : fallback;
  }

  let target = $state(0);

  // --- ticks: tap an ingredient as it goes in; persisted per recipe so a reload
  // mid-prep keeps them. Cleared with one tap or when the version changes.
  let checked = $state<Set<number>>(new Set());
  const checkKey = $derived(`sharp-edge-checked-${recipe.slug}`);
  function toggleCheck(i: number) {
    const next = new Set(checked);
    if (next.has(i)) next.delete(i);
    else next.add(i);
    checked = next;
    try {
      if (next.size) localStorage.setItem(checkKey, JSON.stringify([...next]));
      else localStorage.removeItem(checkKey);
    } catch {
      // storage blocked
    }
  }
  function clearChecks() {
    checked = new Set();
    try {
      localStorage.removeItem(checkKey);
    } catch {
      // storage blocked
    }
  }

  // --- units: a reading lens over the scaled amount, never a change to the recipe
  let units = $state<UnitSystem>('recipe');
  function setUnits(u: UnitSystem) {
    units = u;
    try {
      localStorage.setItem('sharp-edge-units', u);
    } catch {
      // storage blocked
    }
  }
  const UNIT_LABEL: Record<UnitSystem, string> = { recipe: 'as written', metric: 'metric', imperial: 'imperial' };
  let weights = $state(false);
  let swapOpen = $state<number | null>(null);
  // Baker's percentages, only for a dough: null when there is no flour or it can't be weighed.
  const formula = $derived(bakersPercent(shown.ingredients.map((x) => ({ ...x, amount: x.amount * factor }))));

  onMount(() => {
    recordRecent(recipe.slug, recipe.title);
    try {
      const saved = localStorage.getItem('sharp-edge-units') as UnitSystem | null;
      if (saved && UNIT_SYSTEMS.includes(saved)) units = saved;
      const ticks = JSON.parse(localStorage.getItem(checkKey) ?? '[]');
      if (Array.isArray(ticks)) checked = new Set(ticks.filter((n) => Number.isInteger(n)));
    } catch {
      // storage blocked — fresh page
    }
  });

  /** What one ingredient row shows: server display when reconciled and unconverted,
   *  otherwise the client mirror (which the unit lens always goes through). */
  function rowDisplay(ing: Ingredient, i: number): string {
    if (ing.amount === 0) return '—';
    // Weights: rows the density table can't weigh keep their own measure.
    if (weights) {
      const g = gramsDisplay(ing.amount * factor, ing.unit, ing.name);
      // "0 g" (two bay leaves) reads as "none": keep the written measure instead.
      if (g && g !== '0 g') return g;
    }
    if (units === 'recipe') return serverDisplays?.[i] ?? scaledDisplay(ing.amount, ing.unit, factor);
    return convertDisplay(ing.amount * factor, ing.unit, units);
  }

  // hidden-gluten flags on the read page, not just in the editor (CLAUDE.md §1)
  const risky = $derived(new Set(gfRisks(shown.ingredients)));
  // The same scan reported as what *ran*: `gfRisks` is empty for a clean recipe and
  // empty for no recipe at all, so a page that only renders risks says the same
  // nothing for both. Never the word "safe" — eighteen regexes over the words a
  // cook typed do not know what is in the jar (CLAUDE.md §1).
  // The method too: the audit read ingredient rows and nothing else, so a recipe that
  // dredges the beef in flour had a clean list and this line said so.
  const gfChecked = $derived(scanned(shown.ingredients, shown.steps));

  // --- stepper: hold to repeat, tap the number to type, ½× / 2× presets
  let holdTimer: ReturnType<typeof setTimeout> | undefined;
  let holdInterval: ReturnType<typeof setInterval> | undefined;
  function holdStart(delta: number) {
    holdStop();
    holdTimer = setTimeout(() => {
      holdInterval = setInterval(() => setTarget(target + delta), 120);
    }, 400);
  }
  function holdStop() {
    clearTimeout(holdTimer);
    clearInterval(holdInterval);
    holdTimer = undefined;
    holdInterval = undefined;
  }
  let typingYield = $state(false);
  let typedYield = $state('');
  function commitTyped() {
    const n = Number(typedYield);
    if (Number.isFinite(n) && n >= 1) setTarget(Math.round(n));
    typingYield = false;
  }

  async function share() {
    const url = location.href;
    try {
      if (navigator.share) {
        await navigator.share({ title: shownTitle, text: `${shownTitle} — The Sharp Edge`, url });
      } else {
        await navigator.clipboard.writeText(url);
        notify.ok('Link copied');
      }
    } catch {
      // cancelled or unsupported
    }
  }
  // The client mirror renders instantly; the server response is canonical
  // (CLAUDE.md §8) and reconciles shortly after the stepper settles.
  let serverDisplays = $state<string[] | null>(null);
  let reconcileTimer: ReturnType<typeof setTimeout> | undefined;

  $effect.pre(() => {
    // reset when navigating between recipes
    target = data.recipe.base_yield;
    serverDisplays = null;
    selectedVersionId = null;
    checked = new Set();
  });

  const factor = $derived(target / recipe.base_yield);
  // 4× base, or less when the largest pot says so — never below the base itself.
  const maxYield = $derived(
    data.ceiling?.max_factor
      ? Math.min(recipe.base_yield * 4, Math.max(recipe.base_yield, Math.floor(recipe.base_yield * data.ceiling.max_factor)))
      : recipe.base_yield * 4
  );
  const VERDICT_HEAD = { ok: 'everyone here can eat this', swap: 'fine with a swap', warn: 'check before serving', fail: 'not as written' };

  // the ripple: an ochre flash sweeps the list top to bottom, one row every 20 ms
  let flashing = $state(false);
  let flashTimer: ReturnType<typeof setTimeout> | undefined;
  const delays = $derived(rippleDelays(shown.ingredients.length));

  function reconcile(targetYield: number) {
    clearTimeout(reconcileTimer);
    // POST /scale operates on the current version; historical views stay client-side
    if (targetYield === recipe.base_yield || !shown.is_current) return;
    reconcileTimer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/recipes/${recipe.slug}/scale`, {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ target_yield: targetYield })
        });
        if (!res.ok) return;
        const scaled = await res.json();
        if (target === scaled.target_yield) {
          serverDisplays = scaled.ingredients.map((i: { display: string }) => i.display);
        }
      } catch {
        // offline or API down — the client mirror stays on screen
      }
    }, 300);
  }

  function setTarget(next: number) {
    target = Math.min(maxYield, Math.max(1, next));
    serverDisplays = null;
    reconcile(target);
    flashing = true;
    clearTimeout(flashTimer);
    flashTimer = setTimeout(() => (flashing = false), rippleHold(shown.ingredients.length));
  }

  /** Render "**Lead-in:** rest" bold markers from step/note text. */
  function boldParts(text: string): Array<{ bold: boolean; t: string }> {
    const parts: Array<{ bold: boolean; t: string }> = [];
    const re = /\*\*(.+?)\*\*/g;
    let last = 0;
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
      if (m.index > last) parts.push({ bold: false, t: text.slice(last, m.index) });
      parts.push({ bold: true, t: m[1] });
      last = m.index + m[0].length;
    }
    if (last < text.length) parts.push({ bold: false, t: text.slice(last) });
    return parts;
  }

  function sectionChanged(ings: Ingredient[], i: number): string | null {
    const s = ings[i].section ?? null;
    if (!s) return null;
    return i === 0 || ings[i - 1].section !== s ? s : null;
  }
</script>

<svelte:head>
  <title>{recipe.title} — The Sharp Edge</title>
</svelte:head>

<article class="wide pt-7">
  <div class="font-mono text-label text-accent uppercase">{recipe.category}</div>
  <h2 class="font-display mt-1 text-display leading-tight">
    {shownTitle}
    {#if recipe.gf}
      <span
        class="ml-2 inline-block translate-y-[-3px] rounded-chip bg-primary px-2.5 py-1 align-middle font-mono text-[10.5px] text-off-white uppercase tracking-widest"
      >
        GF
      </span>
    {/if}
  </h2>
  {#if shownMeta}
    <p class="mt-1 text-[13.5px] text-faint">{shownMeta}</p>
  {/if}

  <!-- Language lens. Only offered when the page is worth translating. -->
  {#if english}
    <div class="mt-2">
      <Button
        size="md"
        variant={readEnglish ? 'primary' : 'outline'}
        tone={readEnglish ? 'default' : 'quiet'}
        icon="swap"
        onclick={() => (readEnglish = !readEnglish)}
        data-testid="english-toggle"
      >
        {readEnglish ? 'showing English · tap for original' : 'read in English'}
      </Button>
    </div>
  {:else if shown.is_current}
    <form
      method="POST"
      action="?/translate"
      class="mt-2"
      use:enhance={() => {
        translating = true;
        return async ({ result, update }) => {
          await update();
          translating = false;
          if (result.type === 'success') readEnglish = true;
          else notify.error('Could not translate this recipe — the model may be busy. Try again.');
        };
      }}
    >
      <Button
        type="submit"
        variant="outline"
        tone="accent"
        icon="swap"
        loading={translating}
        data-testid="translate-recipe"
      >
        {translating ? 'translating…' : 'read in English'}
      </Button>
    </form>
  {/if}
  {#if recipe.source}
    <p class="mt-1 text-[12.5px] text-faint italic">source: {recipe.source}</p>
  {/if}
  {#if data.lastCooked}
    <p class="qty mt-1 text-[12px] text-faint" data-testid="last-cooked">
      last cooked {new Date(data.lastCooked.finished_at).toLocaleDateString('en-CA', {
        month: 'short',
        day: 'numeric'
      })} · ×{data.lastCooked.scaled_yield}{data.lastCooked.notes ? ` · ${data.lastCooked.notes}` : ''}
    </p>
  {/if}

  {#if data.versions.length > 1}
    <div class="mt-3 flex flex-wrap gap-2" role="group" aria-label="Versions">
      {#each data.versions as v (v.id)}
        <Chip
          selected={shown.id === v.id}
          tone="quiet"
          onclick={() => {
            selectedVersionId = v.is_current ? null : v.id;
            serverDisplays = null;
          }}
        >
          v{v.version}{v.label ? ` · ${v.label}` : ''}{v.is_current ? '' : ' (older)'}
        </Chip>
      {/each}
    </div>
    {#if !shown.is_current}
      <p class="mt-2 inline-block rounded-chip border border-accent px-3 py-1.5 font-mono text-[10.5px] text-accent uppercase tracking-widest">
        viewing an older version
      </p>
    {/if}
  {/if}

  {#if !recipe.noscale}
    <div class="mt-4 flex flex-wrap items-center gap-3 rounded-card bg-primary-deep px-4 py-3 text-off-white">
      <span class="font-mono text-label uppercase opacity-80">Scale</span>
      <Button
        variant="ghost"
        onFill
        icon="minus"
        aria-label="Fewer {recipe.yield_word}"
        onclick={() => setTarget(target - 1)}
        onpointerdown={() => holdStart(-1)}
        onpointerup={holdStop}
        onpointerleave={holdStop}
        onpointercancel={holdStop}
        oncontextmenu={(e) => e.preventDefault()}
      />
      {#if typingYield}
        <!-- svelte-ignore a11y_autofocus -->
        <input
          type="number"
          inputmode="numeric"
          min="1"
          max={maxYield}
          bind:value={typedYield}
          autofocus
          aria-label="Type the number of {recipe.yield_word}"
          class="font-display h-11 w-[4ch] rounded-field bg-[var(--btn-ghost)] text-center text-[22px] text-off-white"
          onblur={commitTyped}
          onkeydown={(e) => {
            if (e.key === 'Enter') commitTyped();
            if (e.key === 'Escape') typingYield = false;
          }}
        />
      {:else}
        <button
          class="font-display min-w-[2.2ch] rounded-field px-1 text-center text-[26px]"
          aria-label="{target} {recipe.yield_word} — tap to type a number"
          onclick={() => {
            typedYield = String(target);
            typingYield = true;
          }}
        >
          {target}
        </button>
      {/if}
      <Button
        variant="ghost"
        onFill
        icon="plus"
        aria-label="More {recipe.yield_word}"
        onclick={() => setTarget(target + 1)}
        onpointerdown={() => holdStart(1)}
        onpointerup={holdStop}
        onpointerleave={holdStop}
        onpointercancel={holdStop}
        oncontextmenu={(e) => e.preventDefault()}
      />
      <span class="text-[13px] opacity-80">{recipe.yield_word}</span>
      <span class="ml-auto flex gap-1">
        <Button
          variant="outline"
          onFill
          aria-label="Halve the recipe"
          onclick={() => setTarget(Math.max(1, Math.round(recipe.base_yield / 2)))}
        >
          ½×
        </Button>
        <Button variant="outline" onFill aria-label="Double the recipe" onclick={() => setTarget(recipe.base_yield * 2)}>
          2×
        </Button>
        <Button variant="outline" onFill onclick={() => setTarget(recipe.base_yield)}>
          base {recipe.base_yield}
        </Button>
      </span>
    </div>
    <div class="mt-2 flex flex-wrap items-center gap-1" role="group" aria-label="Units" data-print="hide">
      <span class="mr-1 font-mono text-[10.5px] text-faint uppercase tracking-widest">amounts</span>
      {#each UNIT_SYSTEMS as u (u)}
        <Chip size="sm" tone="quiet" selected={units === u} onclick={() => setUnits(u)} data-testid="units-{u}">
          {UNIT_LABEL[u]}
        </Chip>
      {/each}
      <Chip size="sm" tone="quiet" selected={weights} onclick={() => (weights = !weights)} data-testid="units-grams">
        grams
      </Chip>
    </div>
  {/if}

  {#if data.ceiling?.limiting && data.ceiling.max_factor != null && data.ceiling.max_factor < 1}
    <p class="mt-1 font-mono text-[11px] text-accent" data-testid="ceiling">
      too much for the {data.ceiling.limiting} as written — use a bigger pot or two
    </p>
  {:else if data.ceiling?.limiting && maxYield < recipe.base_yield * 4}
    <p class="mt-1 font-mono text-[11px] text-faint" data-testid="ceiling">
      up to {maxYield} — the {data.ceiling.limiting} is the largest that fits
    </p>
  {/if}

  <div class="recipe-body mt-6" class:two-column={shown.ingredients.length > 0} data-testid="recipe-body">
    {#if data.verdict === null}
      <Card tone="warning" size="sm" class="mb-3 text-[12.5px]" data-testid="verdict-unknown">
        <Icon name="alert" size={16} /> couldn't check this against who's eating
      </Card>
    {:else if data.verdict}
      <Card tone={data.verdict.verdict === 'ok' ? undefined : 'warning'} size="sm" class="mb-3 text-[12.5px]" data-testid="verdict">
        <strong>{VERDICT_HEAD[data.verdict.verdict]}</strong>
        {#each data.verdict.issues as issue, i (i)}
          <div>
            {issue.diners.length ? `${issue.diners.join(', ')}: ` : ''}{issue.ingredient ? `${issue.ingredient} — ` : ''}{issue.reason}
          </div>
        {/each}
      </Card>
    {/if}
    {#if data.sharedGear === null}
      <!-- The check could not run. Saying nothing would read as "nothing shared". -->
      <Card tone="warning" size="sm" class="mb-3 text-[12.5px]" data-testid="shared-gear-unknown">
        <Icon name="alert" size={16} /> couldn't check the shared gear for a celiac at the table
      </Card>
    {:else if data.sharedGear.length}
      <Card tone="warning" size="sm" class="mb-3 text-[12.5px]" data-testid="shared-gear">
        <Icon name="alert" size={16} /> shared gear keeps gluten around — use a GF-only one or wash it
        first: {data.sharedGear
          .map((g) => (g.step_index != null ? `step ${g.step_index + 1} ${g.name}` : g.name))
          .join(' · ')}
      </Card>
    {/if}
    {#if !shown.ingredients.length && gfChecked.methodRisks.length}
      <!-- A recipe with no ingredient rows still has a method, and the whole gluten
           block used to live inside the `has ingredients` gate — so a recipe whose
           gluten is only in the method warned nowhere at all (CLAUDE.md §1). -->
      <Card tone="warning" size="sm" class="mb-3 text-[12.5px]" data-testid="gf-method-risks">
        <Icon name="alert" size={16} /> gluten in the method: {gfChecked.methodRisks
          .map((r) => `step ${r.step + 1} — ${r.why}`)
          .join(' · ')}
      </Card>
    {/if}
    {#if !shown.ingredients.length && !gfChecked.methodRisks.length}
      <!-- No ingredient rows at all. The quiet half of the audit lived inside the
           ingredients gate, so a photographed page whose rows all landed in the
           method printed nothing — the same blank as an unaudited recipe (CLAUDE.md §1).
           And when nothing ran, it says so: "nothing to check" is not "nothing found". -->
      {#if gfChecked.stepsChecked > 0}
        <p class="mb-3 font-mono text-[10px] tracking-widest text-faint uppercase" data-testid="gf-checked">
          {gfChecked.rules} hidden-gluten rules · 0 ingredients · {gfChecked.stepsChecked} steps · nothing found
        </p>
      {:else}
        <p class="mb-3 font-mono text-[10px] tracking-widest text-accent uppercase" data-testid="gf-unchecked">
          nothing to check yet — no ingredients or method
        </p>
      {/if}
    {/if}
    {#if shown.ingredients.length}
      <section class="ingredients">
        <div class="flex items-end justify-between border-b border-line pb-1">
          <h3 class="font-mono text-label text-primary uppercase">Ingredients</h3>
          {#if checked.size}
            <button
              class="min-h-[32px] font-mono text-[10.5px] text-faint uppercase tracking-widest"
              onclick={clearChecks}
              data-print="hide"
            >
              {checked.size}/{shown.ingredients.length} in · clear
            </button>
          {/if}
        </div>
        {#if !risky.size && !gfChecked.methodRisks.length}
          {#if gfChecked.checked > 0 || gfChecked.stepsChecked > 0}
            <p
              class="mt-2 font-mono text-[10px] tracking-widest text-faint uppercase"
              data-testid="gf-checked"
            >
              {gfChecked.rules} hidden-gluten rules · {gfChecked.checked} ingredients{gfChecked.stepsChecked
                ? ` · ${gfChecked.stepsChecked} steps`
                : ''} · nothing found
            </p>
          {:else}
            <p class="mt-2 font-mono text-[10px] tracking-widest text-accent uppercase" data-testid="gf-unchecked">
              nothing to check yet — no ingredients or method
            </p>
          {/if}
        {/if}
        {#if gfChecked.labelChecks.length}
          <!-- The rules and the shopping list are two tiers on purpose: a broth or a
               paprika is fine made from scratch and hides wheat once jarred, so the
               question belongs where you hold the jar. What was not decided is that
               this page should print "nothing found" over a row its own list flags. -->
          <p
            class="mt-1 font-mono text-[10px] tracking-widest text-accent uppercase"
            data-testid="gf-label-checks"
          >
            on the shopping list, read the label: {gfChecked.labelChecks
              .map((n) => n.split(',')[0])
              .join(' · ')}
          </p>
        {/if}
        {#if risky.size}
          <Card tone="warning" size="sm" class="mt-2 text-[12.5px]" data-testid="gf-risks">
            <Icon name="alert" size={16} /> check the label for gluten: {[...risky]
              .map((n) => n.split(',')[0])
              .join(' · ')}
          </Card>
        {/if}
        {#if gfChecked.methodRisks.length}
          <Card tone="warning" size="sm" class="mt-2 text-[12.5px]" data-testid="gf-method-risks">
            <Icon name="alert" size={16} /> gluten in the method: {gfChecked.methodRisks
              .map((r) => `step ${r.step + 1} — ${r.why}`)
              .join(' · ')}
          </Card>
        {/if}
        {#if formula}
          <p class="mt-2 font-mono text-[11px] text-faint" data-testid="bakers-percent">
            {formula.hydration}% hydration · {formula.flour_g} g flour
          </p>
        {/if}
        <ul class="list-none p-0">
          {#each shown.ingredients as ing, i (i)}
            {@const swap = data.tableConstraints ? forConstraints(ing.name, data.tableConstraints) : null}
            {#if sectionChanged(shown.ingredients, i)}
              <li class="pt-3 pb-1 font-mono text-[10.5px] text-accent uppercase tracking-widest">
                {ing.section}
              </li>
            {/if}
            <li class="flex flex-wrap items-baseline gap-x-2 text-body">
              <button
                class="flex min-h-[44px] min-w-0 flex-1 items-baseline gap-2 text-left"
                data-print="keep"
                class:opacity-45={checked.has(i)}
                aria-pressed={checked.has(i)}
                onclick={() => toggleCheck(i)}
                data-testid="ingredient-row"
              >
                <span class="min-w-0" class:line-through={checked.has(i)}>
                  {ingredientName(i, ing.name)}
                  {#if risky.has(ing.name)}
                    <span
                      class="ml-1 font-mono text-[9.5px] text-accent uppercase tracking-widest"
                      title="check the label for gluten">gf?</span
                    >
                  {/if}
                  {#if ing.note}
                    <!-- The note is read by the gluten audit — it can clear a risk or be
                         the warning — and no surface showed it, so a cook could not see
                         what the scan had seen. -->
                    <span class="text-[12.5px] text-faint" data-testid="ingredient-note"
                      >— {ing.note}</span
                    >
                  {/if}
                </span>
                <span class="leader-dots flex-1" aria-hidden="true"></span>
                <span
                  class="qty shrink-0 text-right text-[14px]"
                  class:flash={flashing && ing.amount !== 0}
                  style:--ripple-delay="{delays[i] ?? 0}ms"
                >
                  {rowDisplay(ing, i)}
                </span>
              </button>
              {#if swap}
                <button
                  class="min-h-[44px] shrink-0 px-1 font-mono text-[10.5px] text-faint uppercase tracking-widest hover:text-primary"
                  aria-expanded={swapOpen === i}
                  aria-label="Swaps for {ing.name}"
                  onclick={() => (swapOpen = swapOpen === i ? null : i)}
                  data-print="hide"
                  data-testid="swap-toggle">swap</button
                >
              {/if}
              {#if swap && swapOpen === i}
                <ul class="mb-2 w-full list-none border-l-2 border-accent pl-3 text-[12.5px]" data-testid="swap-options">
                  {#each swap.options as opt (opt.name)}
                    <li><strong>{opt.name}</strong> <span class="font-mono text-faint">{opt.ratio}</span>{opt.note ? ` — ${opt.note}` : ''}</li>
                  {:else}
                    <li class="text-faint">no swap here suits everyone at the table</li>
                  {/each}
                </ul>
              {/if}
            </li>
          {/each}
        </ul>
      </section>
    {/if}

    <section class="method">
      <h3 class="border-b border-line pb-1 font-mono text-label text-primary uppercase">
        {shown.ingredients.length ? 'Method' : 'The list'}
      </h3>
      <ol class="list-none p-0">
        {#each shown.steps as step, i (i)}
          {@const note = shown.is_current ? notesByStep.get(i) : undefined}
          <li class="relative py-2 pl-10 text-body">
            <span
              class="absolute top-2 left-0 flex h-[26px] w-[26px] items-center justify-center rounded-chip border border-primary font-mono text-[12px] text-primary"
            >
              {i + 1}
            </span>
            {#each boldParts(stepText(i, step.text)) as part, j (j)}
              {#if part.bold}<strong>{part.t}</strong>{:else}{part.t}{/if}
            {/each}
            {#if note}
              <button
                class="mt-1 block border-b border-dotted border-accent pb-0.5 font-mono text-[11px] text-accent tracking-wide"
                onclick={() => (openNote = openNote === i ? null : i)}
                data-testid="margin-note"
              >
                <Icon name="book" size={14} /> {note.title ?? 'library'} — {note.phrase}{note.page != null
                  ? ` · p.${note.page}`
                  : ''}
              </button>
              {#if openNote === i && note.snippet}
                <div transition:settle>
                  <Card size="sm" class="mt-1.5 text-[13px] text-faint">{note.snippet}</Card>
                </div>
              {/if}
            {/if}
          </li>
        {/each}
      </ol>

      {#if !data.annotated && shown.is_current && shown.steps.length}
        <form
          method="POST"
          action="?/illuminate"
          class="mt-3"
          use:enhance={() => {
            illuminating = true;
            return async ({ result, update }) => {
              await update();
              illuminating = false;
              if (result.type !== 'success') notify.error('The library could not annotate this recipe right now.');
            };
          }}
        >
          <Button
            type="submit"
            variant="outline"
            tone="quiet"
            icon="book"
            loading={illuminating}
            data-testid="illuminate"
          >
            {illuminating ? 'consulting the shelf…' : 'illuminate — let the library annotate the steps'}
          </Button>
        </form>
      {/if}
    </section>

    {#if shownNotes.length}
      <section class="notes">
        <h3 class="border-b border-line pb-1 font-mono text-label text-primary uppercase">Notes</h3>
        <Card class="mt-2">
          <ul class="list-none p-0">
            {#each shownNotes as note, i (i)}
              <li class="py-1 text-[13.5px] text-faint">
                —
                {#each boldParts(note) as part, j (j)}
                  {#if part.bold}<strong>{part.t}</strong>{:else}{part.t}{/if}
                {/each}
              </li>
            {/each}
          </ul>
        </Card>
      </section>
    {/if}
  </div>

  <div class="mt-6 flex flex-wrap gap-2" data-print="hide">
    {#if !recipe.noscale}
      <Button
        variant="primary"
        tone="accent"
        icon="play"
        href="/r/{recipe.slug}/cook{target !== recipe.base_yield ? `?yield=${target}` : ''}"
        data-testid="start-cooking"
      >
        Cook
      </Button>
      <form
        method="POST"
        action="?/addToList"
        use:enhance={() => {
          adding = true;
          return async ({ result, update }) => {
            await update({ reset: false });
            adding = false;
            if (result.type === 'success') {
              added = true;
              setTimeout(() => (added = false), 4000);
              notify.ok(`Added ×${target} to the list`, { href: { label: 'open list', url: '/shopping' } });
            } else {
              notify.error('Could not add to the list — is the server reachable?');
            }
          };
        }}
      >
        <input type="hidden" name="target" value={target} />
        <Button type="submit" variant="outline" icon={added ? 'check' : 'plus'} loading={adding} data-testid="add-to-list">
          {adding ? 'adding…' : added ? 'on the list' : 'shopping list'}
        </Button>
      </form>
    {/if}
    <Button variant="primary" icon="chat" href="/ask?recipe={recipe.slug}">Ask about this recipe</Button>
    <Button variant="outline" tone="accent" icon="edit" href="/r/{recipe.slug}/edit">Edit</Button>
    <Button variant="outline" tone="quiet" icon="share" onclick={share} aria-label="Share this recipe">share</Button>
    <Button variant="outline" tone="quiet" icon="print" onclick={() => window.print()}>print</Button>
    <Button variant="outline" icon="arrow-left" href="/">all recipes</Button>
  </div>
</article>

<style>
  /* From 900 px (iPad landscape, a 13" in portrait, two-thirds Split View) the page
     reads in two columns inside the 960 px shell: what goes in on the left, what to
     do with it on the right, notes underneath. The ingredient list sticks, because
     the whole point is reading it while scrolling the method.
     docs/design-language.md — "Surfaces and widths". */
  @media (min-width: 900px) {
    .recipe-body.two-column {
      display: grid;
      grid-template-columns: minmax(0, 19rem) minmax(0, 1fr);
      column-gap: 2.5rem;
      align-items: start;
    }
    .recipe-body.two-column :global(.ingredients) {
      position: sticky;
      top: 0.75rem;
    }
    .recipe-body.two-column :global(.method) {
      grid-column: 2;
      grid-row: 1;
    }
    .recipe-body.two-column :global(.notes) {
      grid-column: 1 / -1;
      margin-top: 1.5rem;
    }
  }
</style>
