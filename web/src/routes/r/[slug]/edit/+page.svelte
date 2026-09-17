<script lang="ts">
  import { onMount } from 'svelte';
  import { enhance } from '$app/forms';
  import { gfRisks } from '$lib/gf';
  import { notify } from '$lib/toast';
  import { guardUnsaved } from '$lib/unsaved';
  import { ALLOWED_UNITS, CATEGORY_ORDER } from '$lib/types';
  import Icon from '$lib/components/ui/Icon.svelte';
  import type { Ingredient, PageRef, RecipeUpdate, Step } from '$lib/types';

  let { data, form } = $props();

  const recipe = data.recipe;
  const v = recipe.current_version;

  // --- editable state, seeded from the current version ---
  let title = $state(recipe.title);
  let category = $state(recipe.category);
  let meta = $state(recipe.meta ?? '');
  let base_yield = $state(recipe.base_yield);
  let yield_word = $state(recipe.yield_word);
  let gf = $state(recipe.gf);
  let noscale = $state(recipe.noscale);
  let source = $state(recipe.source ?? '');
  let label = $state('');

  let ingredients = $state<Ingredient[]>(v.ingredients.map((i) => ({ ...i })));
  let steps = $state<Step[]>(v.steps.map((s) => ({ ...s })));
  let notes = $state<string[]>([...v.notes]);
  let tags = $state<string[]>([...(recipe.tags ?? [])]);
  let newTag = $state('');
  let pages = $state<PageRef[]>((recipe.pages ?? []).map((p) => ({ ...p })));

  function addTag() {
    const t = newTag.trim();
    if (t && !tags.some((x) => x.toLowerCase() === t.toLowerCase())) tags.push(t);
    newTag = '';
  }

  // photo import: a returned draft prefills the fields — nothing saved until
  // the cook reviews and hits Save
  interface PhotoDraft {
    title?: string;
    meta?: string | null;
    base_yield?: number;
    yield_word?: string;
    ingredients?: Ingredient[];
    steps?: Step[];
    notes?: string[];
  }
  let photoBusy = $state(false);
  let urlBusy = $state(false);
  // a slow vision model can be abandoned: enhance hands us its AbortController
  let importAbort: AbortController | null = null;
  function cancelImport() {
    importAbort?.abort();
    importAbort = null;
    photoBusy = false;
    urlBusy = false;
  }
  let translating = $state(false);
  let appliedDraft: unknown = null;
  $effect(() => {
    const draft = form && 'draft' in form ? (form.draft as PhotoDraft) : null;
    if (!draft || draft === appliedDraft) return;
    appliedDraft = draft;
    title = draft.title ?? title;
    if (draft.meta) meta = draft.meta;
    base_yield = draft.base_yield ?? base_yield;
    yield_word = draft.yield_word ?? yield_word;
    if (draft.ingredients?.length) ingredients = draft.ingredients.map((i) => ({ ...i }));
    if (draft.steps?.length) steps = draft.steps.map((s) => ({ ...s }));
    if (draft.notes?.length) notes = [...draft.notes];
    if (form && 'source' in form && typeof form.source === 'string') {
      source = form.source; // bare domain from URL import
      label = label || 'imported from url';
    } else if (translating) {
      label = label || 'translated to English';
    } else {
      label = label || 'from photo';
    }
    translating = false;
  });

  let saving = $state(false);
  let saved = false;
  let initialJson = '';
  onMount(() => {
    initialJson = payloadJson;
    return guardUnsaved(() => !saving && !saved && initialJson !== '' && payloadJson !== initialJson);
  });

  // --- list helpers ---
  function move<T>(arr: T[], i: number, dir: -1 | 1) {
    const j = i + dir;
    if (j < 0 || j >= arr.length) return;
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }

  const addIngredient = () => ingredients.push({ amount: 0, unit: '', name: '' });
  const addStep = () => steps.push({ text: '' });
  const addNote = () => notes.push('');

  // --- payload sent to the server action (typed, so JSON keeps number/bool types) ---
  const payload = $derived<RecipeUpdate>({
    title: title.trim(),
    category,
    meta: meta.trim() || null,
    base_yield,
    yield_word: yield_word.trim(),
    gf,
    noscale,
    source: source.trim() || null,
    label: label.trim() || null,
    ingredients: ingredients.map((i) => ({
      amount: Number(i.amount) || 0,
      unit: i.unit ?? '',
      name: (i.name ?? '').trim(),
      ...(i.note?.trim() ? { note: i.note.trim() } : {}),
      ...(i.section?.trim() ? { section: i.section.trim() } : {})
    })),
    steps: steps
      .filter((s) => s.text.trim())
      .map((s) => ({
        text: s.text.trim(),
        ...(s.timer_seconds != null && s.timer_seconds !== ('' as unknown)
          ? { timer_seconds: Number(s.timer_seconds) }
          : {})
      })),
    notes: notes.map((n) => n.trim()).filter(Boolean),
    tags,
    pages: pages
      .filter((p) => Number(p.page_number) >= 1)
      .map((p) => ({
        page_number: Number(p.page_number),
        section: p.section?.trim() || null
      }))
  });

  const payloadJson = $derived(JSON.stringify(payload));

  const labelCls = 'font-mono-label text-[10.5px] uppercase tracking-widest';
  const inputCls =
    'w-full rounded-lg border bg-[var(--card)] px-3 py-2 text-[15px] outline-none focus:border-[var(--primary)]';
  const btnGhost =
    'font-mono-label min-h-[44px] rounded-full border px-4 text-[11px] uppercase tracking-widest';
</script>

<svelte:head>
  <title>Edit {recipe.title} — The Sharp Edge</title>
</svelte:head>

{#if data.photoImport}
  <form
    method="POST"
    action="?/photo"
    enctype="multipart/form-data"
    class="pt-7"
    use:enhance={({ controller }) => {
      photoBusy = true;
      importAbort = controller;
      return async ({ result, update }) => {
        await update({ reset: false });
        photoBusy = false;
        importAbort = null;
        if (result.type === 'error') notify.error('Could not read the photo — the vision model may be busy.');
      };
    }}
  >
    <label
      class="font-mono-label inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-full border px-5 text-[11px] uppercase tracking-widest"
      style="border-color: var(--accent); color: var(--accent)"
    >
      {#if photoBusy}reading the page… (about 15 s){:else}<Icon name="camera" size={16} /> import from photo{/if}
      <input
        type="file"
        name="photo"
        accept="image/*"
        capture="environment"
        class="hidden"
        disabled={photoBusy}
        onchange={(e) => (e.currentTarget as HTMLInputElement).form?.requestSubmit()}
      />
    </label>
    {#if photoBusy}
      <button type="button" class="font-mono-label ml-2 min-h-[44px] rounded-full border px-4 text-[11px] uppercase tracking-widest" style="border-color: var(--line); color: var(--faint)" onclick={cancelImport}>cancel</button>
    {:else}
      <span class="ml-2 text-[12px]" style="color: var(--faint)">
        a page from your notebook becomes a draft — review before saving
      </span>
    {/if}
  </form>
{/if}

<form
  method="POST"
  action="?/url"
  class="mt-3 flex gap-2"
  use:enhance={({ controller }) => {
    urlBusy = true;
    importAbort = controller;
    return async ({ result, update }) => {
      await update({ reset: false });
      urlBusy = false;
      importAbort = null;
      if (result.type === 'error') notify.error('Could not import that address.');
    };
  }}
>
  <input
    name="url"
    type="url"
    placeholder="…or paste a recipe URL"
    class="min-h-[44px] flex-1 rounded-full border px-4 text-[14px]"
    style="border-color: var(--line); background: var(--card); color: var(--ink)"
  />
  {#if urlBusy}
    <button type="button" class="font-mono-label min-h-[44px] rounded-full border px-4 text-[11px] uppercase tracking-widest" style="border-color: var(--line); color: var(--faint)" onclick={cancelImport}>cancel</button>
  {:else}
    <button
      type="submit"
      class="font-mono-label min-h-[44px] rounded-full border px-5 text-[11px] uppercase tracking-widest"
      style="border-color: var(--accent); color: var(--accent)"
    >
      import
    </button>
  {/if}
</form>
{#if form && 'gfRisks' in form && Array.isArray(form.gfRisks) && form.gfRisks.length}
  <p class="mt-2 rounded-lg border px-3 py-2 text-[13px]" style="border-color: var(--accent); color: var(--accent); background: var(--accent-wash)">
    Imported with possible hidden gluten: {form.gfRisks.map((r: { ingredient: string }) => r.ingredient).join(' · ')}
  </p>
{/if}

<form
  method="POST"
  action="?/save"
  class="pt-7 pb-16"
  use:enhance={() => {
    saving = true;
    return async ({ result, update }) => {
      if (result.type === 'redirect') saved = true;
      else if (result.type === 'error') notify.error('Could not save — is the server reachable?');
      await update();
      saving = false;
    };
  }}
>
  <input type="hidden" name="payload" value={payloadJson} />

  <div class="flex items-baseline justify-between">
    <div class="{labelCls}" style="color: var(--accent)">Edit recipe</div>
    <div class="{labelCls}" style="color: var(--faint)">/{recipe.slug}</div>
  </div>
  <h2 class="font-display mt-1 text-[clamp(22px,5vw,30px)] leading-tight">{recipe.title}</h2>

  {#if form?.message}
    <p
      class="mt-3 rounded-lg border px-3 py-2 text-[13.5px]"
      style="border-color: var(--accent); color: var(--accent); background: var(--accent-wash)"
    >
      {form.message}
    </p>
  {/if}

  <!-- Metadata -->
  <section class="mt-5 grid gap-3">
    <label class="grid gap-1">
      <span class="{labelCls}" style="color: var(--primary)">Title</span>
      <input class={inputCls} style="border-color: var(--line)" bind:value={title} required />
    </label>

    <div class="grid grid-cols-2 gap-3">
      <label class="grid gap-1">
        <span class="{labelCls}" style="color: var(--primary)">Category</span>
        <select class={inputCls} style="border-color: var(--line)" bind:value={category}>
          {#each CATEGORY_ORDER as c (c)}
            <option value={c}>{c}</option>
          {/each}
        </select>
      </label>
      <label class="grid gap-1">
        <span class="{labelCls}" style="color: var(--primary)">Source</span>
        <input class={inputCls} style="border-color: var(--line)" bind:value={source} />
      </label>
    </div>

    <label class="grid gap-1">
      <span class="{labelCls}" style="color: var(--primary)">Meta line</span>
      <input class={inputCls} style="border-color: var(--line)" bind:value={meta} />
    </label>

    <div class="grid grid-cols-2 gap-3">
      <label class="grid gap-1">
        <span class="{labelCls}" style="color: var(--primary)">Base yield</span>
        <input
          type="number"
          min="1"
          class="{inputCls} font-mono-label"
          style="border-color: var(--line)"
          bind:value={base_yield}
        />
      </label>
      <label class="grid gap-1">
        <span class="{labelCls}" style="color: var(--primary)">Yield word</span>
        <input class={inputCls} style="border-color: var(--line)" bind:value={yield_word} />
      </label>
    </div>

    {#if gf}
      {@const risks = gfRisks(ingredients)}
      {#if risks.length}
        <p
          class="rounded-lg border px-3 py-2 text-[13.5px]"
          style="border-color: var(--accent); color: var(--accent); background: var(--accent-wash)"
          data-testid="gf-warning"
        >
          Marked GF but these may hide gluten: {risks.join(' · ')}. Check labels or swap
          (soy sauce → GF tamari).
        </p>
      {/if}
    {/if}

    <div class="flex gap-5 pt-1">
      <label class="flex items-center gap-2 text-[14px]">
        <input type="checkbox" class="h-5 w-5" bind:checked={gf} />
        <span class="{labelCls}" style="color: var(--primary)">Gluten-free</span>
      </label>
      <label class="flex items-center gap-2 text-[14px]">
        <input type="checkbox" class="h-5 w-5" bind:checked={noscale} />
        <span class="{labelCls}" style="color: var(--primary)">Doesn't scale</span>
      </label>
    </div>

    <label class="grid gap-1">
      <span class="{labelCls}" style="color: var(--primary)">Version label (optional)</span>
      <input
        class={inputCls}
        style="border-color: var(--line)"
        placeholder="e.g. overnight"
        bind:value={label}
      />
    </label>

    <div class="grid gap-1">
      <span class="{labelCls}" style="color: var(--primary)">Tags</span>
      <div class="flex flex-wrap items-center gap-2">
        {#each tags as tag, i (tag)}
          <span
            class="font-mono-label inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[11px] uppercase tracking-widest"
            style="border-color: var(--primary); color: var(--ink-accent); background: var(--card)"
          >
            {tag}
            <button type="button" aria-label="Remove tag {tag}" class="inline-flex" style="color: var(--accent)" onclick={() => tags.splice(i, 1)}><Icon name="x" size={12} /></button>
          </span>
        {/each}
        <input
          aria-label="Add tag"
          placeholder="+ tag"
          class="w-[8rem] rounded-full border bg-[var(--card)] px-3 py-1.5 text-[13px] outline-none"
          style="border-color: var(--line)"
          bind:value={newTag}
          onkeydown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              addTag();
            }
          }}
          onblur={addTag}
        />
      </div>
    </div>

    <div class="grid gap-1">
      <span class="{labelCls}" style="color: var(--primary)">Notebook pages</span>
      {#each pages as p, i (i)}
        <div class="flex items-center gap-2">
          <input
            type="number"
            min="1"
            aria-label="Page number"
            class="qty w-[5.5rem] rounded-lg border bg-[var(--card)] px-2 py-1.5 text-[14px] outline-none"
            style="border-color: var(--line)"
            bind:value={p.page_number}
          />
          <input
            aria-label="Notebook section"
            placeholder="section (e.g. Sauces)"
            class="min-w-0 flex-1 rounded-lg border bg-[var(--card)] px-2 py-1.5 text-[13px] outline-none"
            style="border-color: var(--line)"
            bind:value={p.section}
          />
          <button type="button" aria-label="Remove page" class="grid h-9 w-9 shrink-0 place-items-center rounded-lg border" style="border-color: var(--accent); color: var(--accent)" onclick={() => pages.splice(i, 1)}><Icon name="x" size={16} /></button>
        </div>
      {/each}
      <button
        type="button"
        class="{btnGhost} justify-self-start"
        style="border-color: var(--primary); color: var(--primary)"
        onclick={() => pages.push({ page_number: 1, section: null })}
      >
        + notebook page
      </button>
    </div>
  </section>

  <!-- Ingredients -->
  <h3
    class="font-mono-label mt-7 flex items-center justify-between border-b pb-1 text-xs uppercase tracking-widest"
    style="border-color: var(--line); color: var(--primary)"
  >
    Ingredients
    <span class="text-[10px] normal-case" style="color: var(--faint)">amount 0 = to taste</span>
  </h3>
  <ul class="mt-2 grid list-none gap-2 p-0">
    {#each ingredients as ing, i (i)}
      <li class="rounded-xl border p-2.5" style="border-color: var(--line); background: var(--card)">
        <div class="flex gap-2">
          <input
            type="number"
            step="0.001"
            min="0"
            aria-label="Amount"
            class="qty w-[5.5rem] shrink-0 rounded-lg border bg-[var(--card)] px-2 py-2 text-[15px] outline-none"
            style="border-color: var(--line)"
            bind:value={ing.amount}
          />
          <select
            aria-label="Unit"
            class="font-mono-label w-[4.5rem] shrink-0 rounded-lg border bg-[var(--card)] px-1 py-2 text-[13px] outline-none"
            style="border-color: var(--line)"
            bind:value={ing.unit}
          >
            {#each ALLOWED_UNITS as u (u)}
              <option value={u}>{u === '' ? '—' : u}</option>
            {/each}
          </select>
          <input
            aria-label="Name"
            placeholder="ingredient"
            class="min-w-0 flex-1 rounded-lg border bg-[var(--card)] px-2 py-2 text-[15px] outline-none"
            style="border-color: var(--line)"
            bind:value={ing.name}
          />
        </div>
        <div class="mt-2 flex gap-2">
          <input
            aria-label="Section"
            placeholder="section (optional)"
            class="min-w-0 flex-1 rounded-lg border bg-[var(--card)] px-2 py-1.5 text-[13px] outline-none"
            style="border-color: var(--line)"
            bind:value={ing.section}
          />
          <input
            aria-label="Note"
            placeholder="note (optional)"
            class="min-w-0 flex-1 rounded-lg border bg-[var(--card)] px-2 py-1.5 text-[13px] outline-none"
            style="border-color: var(--line)"
            bind:value={ing.note}
          />
          <div class="flex shrink-0 gap-1">
            <button
              type="button"
              aria-label="Move up"
              class="grid h-9 w-9 place-items-center rounded-lg border"
              style="border-color: var(--line)"
              onclick={() => move(ingredients, i, -1)}><Icon name="arrow-up" size={16} /></button
            >
            <button
              type="button"
              aria-label="Move down"
              class="grid h-9 w-9 place-items-center rounded-lg border"
              style="border-color: var(--line)"
              onclick={() => move(ingredients, i, 1)}><Icon name="arrow-down" size={16} /></button
            >
            <button
              type="button"
              aria-label="Remove ingredient"
              class="grid h-9 w-9 place-items-center rounded-lg border"
              style="border-color: var(--accent); color: var(--accent)"
              onclick={() => ingredients.splice(i, 1)}><Icon name="x" size={16} /></button
            >
          </div>
        </div>
      </li>
    {/each}
  </ul>
  <button type="button" class="{btnGhost} mt-2" style="border-color: var(--primary); color: var(--primary)" onclick={addIngredient}>
    + ingredient
  </button>

  <!-- Steps -->
  <h3
    class="font-mono-label mt-7 border-b pb-1 text-xs uppercase tracking-widest"
    style="border-color: var(--line); color: var(--primary)"
  >
    Method
  </h3>
  <ol class="mt-2 grid list-none gap-2 p-0">
    {#each steps as step, i (i)}
      <li class="rounded-xl border p-2.5" style="border-color: var(--line); background: var(--card)">
        <div class="flex gap-2">
          <span
            class="font-mono-label mt-1 flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-full border text-[12px]"
            style="border-color: var(--primary); color: var(--primary)">{i + 1}</span
          >
          <textarea
            aria-label="Step {i + 1}"
            rows="2"
            placeholder="step text — **Lead-in:** supported"
            class="min-w-0 flex-1 rounded-lg border bg-[var(--card)] px-2 py-2 text-[15px] outline-none"
            style="border-color: var(--line)"
            bind:value={step.text}
          ></textarea>
        </div>
        <div class="mt-2 flex items-center gap-2">
          <span class="{labelCls}" style="color: var(--faint)">timer (s)</span>
          <input
            type="number"
            min="0"
            aria-label="Timer seconds"
            class="qty w-[6rem] rounded-lg border bg-[var(--card)] px-2 py-1.5 text-[14px] outline-none"
            style="border-color: var(--line)"
            bind:value={step.timer_seconds}
          />
          <div class="ml-auto flex shrink-0 gap-1">
            <button type="button" aria-label="Move up" class="grid h-9 w-9 place-items-center rounded-lg border" style="border-color: var(--line)" onclick={() => move(steps, i, -1)}><Icon name="arrow-up" size={16} /></button>
            <button type="button" aria-label="Move down" class="grid h-9 w-9 place-items-center rounded-lg border" style="border-color: var(--line)" onclick={() => move(steps, i, 1)}><Icon name="arrow-down" size={16} /></button>
            <button type="button" aria-label="Remove step" class="grid h-9 w-9 place-items-center rounded-lg border" style="border-color: var(--accent); color: var(--accent)" onclick={() => steps.splice(i, 1)}><Icon name="x" size={16} /></button>
          </div>
        </div>
      </li>
    {/each}
  </ol>
  <button type="button" class="{btnGhost} mt-2" style="border-color: var(--primary); color: var(--primary)" onclick={addStep}>
    + step
  </button>

  <!-- Notes -->
  <h3
    class="font-mono-label mt-7 border-b pb-1 text-xs uppercase tracking-widest"
    style="border-color: var(--line); color: var(--primary)"
  >
    Notes
  </h3>
  <ul class="mt-2 grid list-none gap-2 p-0">
    {#each notes as _, i (i)}
      <li class="flex gap-2">
        <input
          aria-label="Note {i + 1}"
          placeholder="note — **Lead-in:** supported"
          class="min-w-0 flex-1 rounded-lg border bg-[var(--card)] px-2 py-2 text-[14px] outline-none"
          style="border-color: var(--line)"
          bind:value={notes[i]}
        />
        <button type="button" aria-label="Remove note" class="grid h-9 w-9 shrink-0 place-items-center rounded-lg border" style="border-color: var(--accent); color: var(--accent)" onclick={() => notes.splice(i, 1)}><Icon name="x" size={16} /></button>
      </li>
    {/each}
  </ul>
  <button type="button" class="{btnGhost} mt-2" style="border-color: var(--primary); color: var(--primary)" onclick={addNote}>
    + note
  </button>

  <!-- Actions -->
  <div class="mt-8 flex gap-2">
    <button
      type="submit"
      disabled={saving}
      class="font-mono-label min-h-[48px] flex-1 rounded-full px-5 text-[12px] uppercase tracking-widest disabled:opacity-60"
      style="background: var(--primary-deep); color: var(--off-white)"
    >
      {saving ? 'Saving…' : 'Save new version'}
    </button>
    <button
      type="submit"
      formaction="?/translate"
      disabled={saving}
      class="font-mono-label min-h-[48px] rounded-full border px-4 text-[11px] uppercase tracking-widest disabled:opacity-60"
      style="border-color: var(--accent); color: var(--accent)"
      title="Rewrite this recipe in English. Amounts stay exactly as they are."
      onclick={() => (translating = true)}
    >
      <Icon name="swap" size={14} /> English
    </button>
    <a
      href="/r/{recipe.slug}"
      class="font-mono-label flex min-h-[48px] items-center rounded-full border px-5 text-[12px] uppercase tracking-widest no-underline"
      style="border-color: var(--primary-deep); color: var(--ink-accent)"
    >
      Cancel
    </a>
  </div>
</form>
