<script lang="ts">
  import { onMount } from 'svelte';
  import { flip } from 'svelte/animate';
  import { enhance } from '$app/forms';
  import { gfRisks, scanSteps } from '$lib/gf';
  import { notify } from '$lib/toast';
  import { settle, VERBS } from '$lib/motion';
  import { ALLOWED_UNITS, CATEGORY_ORDER } from '$lib/types';
  import { draftStore, guardUnsaved } from '$lib/unsaved';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Checkbox from '$lib/components/ui/Checkbox.svelte';
  import Field from '$lib/components/ui/Field.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Select from '$lib/components/ui/Select.svelte';
  import Textarea from '$lib/components/ui/Textarea.svelte';
  import type { Ingredient, PageRef, RecipeFull, RecipeUpdate, Step } from '$lib/types';

  /**
   * The one authoring form — there is no second one.
   *
   * `edit` PUTs a new (append-only) version of an existing recipe and carries the
   * things only an existing recipe has: the photo and URL importers, the version
   * label, tags, and the notebook page mapping. `new` POSTs a new recipe and adds
   * the slug field — permanent once saved, because QR codes are printed against it
   * (CLAUDE.md §5).
   *
   * Both modes submit through a SvelteKit form action: the API proxy at
   * routes/api/[...path] forwards no Authorization header, so a client-side POST
   * would 401. env.API_TOKEN is injected server-side in lib/api.ts.
   */
  let {
    mode = 'edit',
    recipe = undefined,
    initial = undefined,
    form = undefined,
    photoImport = false,
    eyebrow,
    heading,
    submitLabel,
    cancelHref
  }: {
    mode?: 'edit' | 'new';
    recipe?: RecipeFull;
    initial?: Partial<RecipeFull> & { ingredients?: Ingredient[]; steps?: Step[]; notes?: string[] };
    form?: { message?: string } | null;
    /** whether the API can read a photographed page (edit mode shows the importers) */
    photoImport?: boolean;
    eyebrow: string;
    heading: string;
    submitLabel: string;
    cancelHref: string;
  } = $props();

  const creating = mode === 'new';
  const v = recipe?.current_version;
  const seed = initial ?? {};

  // --- editable state ---
  let slug = $state(recipe?.slug ?? seed.slug ?? '');
  let slugTouched = $state(false);
  let slugNotice = $state<string | null>(null);
  let title = $state(recipe?.title ?? seed.title ?? '');
  let category = $state(recipe?.category ?? seed.category ?? CATEGORY_ORDER[0]);
  let meta = $state(recipe?.meta ?? seed.meta ?? '');
  let base_yield = $state(recipe?.base_yield ?? seed.base_yield ?? 4);
  let yield_word = $state(recipe?.yield_word ?? seed.yield_word ?? 'servings');
  let gf = $state(recipe?.gf ?? seed.gf ?? false);
  let noscale = $state(recipe?.noscale ?? seed.noscale ?? false);
  let source = $state(recipe?.source ?? seed.source ?? '');
  // From the library: corpus content stays inside this deployment (CLAUDE.md §1),
  // so a private recipe never reaches master.md or the printed cards.
  let isPrivate = $state((recipe as { private?: boolean } | undefined)?.private ?? seed.private ?? false);
  let label = $state('');
  // A half-finished recipe stays out of the index until reviewed. There is no DELETE
  // endpoint, so drafts are the only way back from an accidental save.
  let draft = $state(creating ? true : recipe?.status === 'draft');

  let ingredients = $state<Ingredient[]>(
    (v?.ingredients ?? seed.ingredients ?? []).map((i) => ({ ...i }))
  );
  let steps = $state<Step[]>((v?.steps ?? seed.steps ?? []).map((s) => ({ ...s })));
  let notes = $state<string[]>([...(v?.notes ?? seed.notes ?? [])]);
  // edit only: a recipe that exists can be tagged and mapped to notebook pages
  let tags = $state<string[]>([...(recipe?.tags ?? [])]);
  let newTag = $state('');
  let pages = $state<PageRef[]>((recipe?.pages ?? []).map((p) => ({ ...p })));

  let saving = $state(false);

  function addTag() {
    const t = newTag.trim();
    if (t && !tags.some((x) => x.toLowerCase() === t.toLowerCase())) tags.push(t);
    newTag = '';
  }

  // --- list helpers ---
  function move<T>(arr: T[], i: number, dir: -1 | 1) {
    const j = i + dir;
    if (j < 0 || j >= arr.length) return;
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }

  const addIngredient = () => ingredients.push({ amount: 0, unit: '', name: '' });
  const addStep = () => steps.push({ text: '' });
  const addNote = () => notes.push('');

  // rows reorder on the `lift`/`settle` clock rather than teleporting
  const FLIP = { duration: VERBS.settle.duration_ms };

  // Hidden gluten, live, while the recipe is being typed (CLAUDE.md §1).
  // Not gated on `gf`: the warning existed to inform the gluten-free claim, and gating
  // it on that claim meant it only appeared *after* the box was ticked. Typing a recipe
  // with soy sauce in it showed nothing at all, which is the moment it was most worth
  // saying something.
  const risks = $derived(gfRisks(ingredients));
  // The method too — this is the screen where the cook ticks "Gluten-free", and it read
  // only the ingredient rows, so a recipe whose gluten is in step 3 was ticked with no
  // warning at all (CLAUDE.md §1).
  const methodRisks = $derived(scanSteps(steps));
  // …and the same answer per row. The warning sits under the title fields, about
  // fourteen hundred pixels above the ingredient that caused it on a filled-in recipe,
  // and named the ingredient in prose. A cook scrolling the rows saw nothing on the row
  // itself, which is where the decision is actually made (CLAUDE.md §1).
  const riskyNames = $derived(new Set(risks));

  // --- slug (new only) ---
  // The server owns slug generation so web and iOS produce identical slugs, and it
  // reports a collision before the POST can 409.
  let slugTimer: ReturnType<typeof setTimeout> | undefined;
  function refreshSlug() {
    if (!creating || slugTouched) return;
    clearTimeout(slugTimer);
    const probe = title;
    slugTimer = setTimeout(async () => {
      if (!probe.trim()) return;
      try {
        const res = await fetch('/api/parse/slug', {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ title: probe })
        });
        if (!res.ok) return;
        const body = await res.json();
        slug = body.slug;
        slugNotice = body.available ? null : 'That address is already taken — edit it before saving.';
      } catch {
        /* offline: the typed slug still works */
      }
    }, 350);
  }

  // --- importers (edit only): a photographed page or a pasted address becomes a
  // draft that prefills these fields. Nothing is saved until the cook hits Save.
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
  let translating = $state(false);
  // a slow vision model can be abandoned: enhance hands us its AbortController
  let importAbort: AbortController | null = null;
  function cancelImport() {
    importAbort?.abort();
    importAbort = null;
    photoBusy = false;
    urlBusy = false;
  }
  let appliedDraft: unknown = null;
  $effect(() => {
    if (creating) return; // the new page seeds its own form and remounts it
    const incoming = form && 'draft' in form ? (form.draft as PhotoDraft) : null;
    if (!incoming || incoming === appliedDraft) return;
    appliedDraft = incoming;
    title = incoming.title ?? title;
    if (incoming.meta) meta = incoming.meta;
    base_yield = incoming.base_yield ?? base_yield;
    yield_word = incoming.yield_word ?? yield_word;
    if (incoming.ingredients?.length) ingredients = incoming.ingredients.map((i) => ({ ...i }));
    if (incoming.steps?.length) steps = incoming.steps.map((s) => ({ ...s }));
    if (incoming.notes?.length) notes = [...incoming.notes];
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

  // --- payload sent to the server action (typed, so JSON keeps number/bool types) ---
  const payload = $derived<RecipeUpdate & { slug?: string }>({
    ...(creating ? { slug: slug.trim() } : {}),
    title: title.trim(),
    category,
    meta: meta.trim() || null,
    base_yield,
    yield_word: yield_word.trim(),
    gf,
    noscale,
    source: source.trim() || null,
    private: isPrivate,
    status: draft ? 'draft' : 'active',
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
    ...(creating
      ? {}
      : {
          tags,
          pages: pages
            .filter((p) => Number(p.page_number) >= 1)
            .map((p) => ({ page_number: Number(p.page_number), section: p.section?.trim() || null }))
        })
  });

  const payloadJson = $derived(JSON.stringify(payload));

  // Unsaved changes: warn before leaving, and (for a new recipe) autosave a draft
  // so a killed tab does not lose ten minutes of typing.
  let initialJson = '';
  let saved = false;
  const dirty = () => !saving && !saved && initialJson !== '' && payloadJson !== initialJson;
  const drafts = draftStore<{ payload: RecipeUpdate & { slug?: string; label?: string }; savedAt: number }>(
    creating ? 'new' : `edit-${recipe?.slug ?? ''}`
  );
  onMount(() => {
    initialJson = payloadJson;
    const stash = creating ? drafts.load() : null;
    if (stash && !seed.title && stash.payload.title) {
      const when = new Date(stash.savedAt).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
      notify.ok(`Unsaved draft “${stash.payload.title}” from ${when}`, {
        ms: 0,
        action: {
          label: 'restore',
          run: () => {
            const d = stash.payload;
            slug = d.slug ?? slug;
            title = d.title ?? title;
            category = d.category ?? category;
            meta = d.meta ?? meta;
            base_yield = d.base_yield ?? base_yield;
            yield_word = d.yield_word ?? yield_word;
            gf = d.gf ?? gf;
            noscale = d.noscale ?? noscale;
            source = d.source ?? source;
            ingredients = (d.ingredients ?? []).map((i) => ({ ...i }));
            steps = (d.steps ?? []).map((st) => ({ ...st }));
            notes = [...(d.notes ?? [])];
          }
        }
      });
    }
    return guardUnsaved(dirty);
  });
  $effect(() => {
    if (!creating) return;
    if (dirty()) drafts.save({ payload: { ...payload, slug, label }, savedAt: Date.now() });
  });

  const SECTION = 'mt-7 flex items-center justify-between border-b border-line pb-1 font-mono text-label text-primary uppercase';
</script>

{#if !creating}
  <!-- Importers: a page from the cook's own notebook, or an address. Both land as a
       draft in these fields for review — nothing saves until Save. -->
  <div class="grid gap-2 pt-7">
    {#if photoImport}
      <form
        method="POST"
        action="?/photo"
        enctype="multipart/form-data"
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
        <div class="flex flex-wrap items-center gap-2">
          <label
            class="lift inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-chip border border-accent px-5 font-mono text-label text-accent uppercase"
          >
            {#if photoBusy}
              reading the page… (about 15 s)
            {:else}
              <Icon name="camera" size={18} /> import from photo
            {/if}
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
            <Button variant="outline" tone="quiet" onclick={cancelImport}>cancel</Button>
          {:else}
            <span class="text-[12px] text-faint">
              a page from your notebook becomes a draft — review before saving
            </span>
          {/if}
        </div>
      </form>
    {/if}

    <form
      method="POST"
      action="?/url"
      class="flex gap-2"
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
      <Input name="url" type="url" shape="chip" placeholder="…or paste a recipe URL" aria-label="Recipe URL" class="flex-1" />
      {#if urlBusy}
        <Button variant="outline" tone="quiet" onclick={cancelImport}>cancel</Button>
      {:else}
        <Button type="submit" variant="outline" tone="accent">import</Button>
      {/if}
    </form>

    {#if form && 'gfRisks' in form && Array.isArray(form.gfRisks) && form.gfRisks.length}
      <Card tone="warning" size="sm" class="text-[13px]">
        Imported with possible hidden gluten: {form.gfRisks
          .map((r: { ingredient: string }) => r.ingredient)
          .join(' · ')}
      </Card>
    {/if}
  </div>
{/if}

<form
  method="POST"
  action="?/save"
  class="pt-7 pb-16"
  use:enhance={() => {
    saving = true;
    return async ({ result, update }) => {
      if (result.type === 'redirect') {
        // saved: nothing to guard, nothing to restore
        saved = true;
        drafts.clear();
      } else if (result.type === 'error') {
        notify.error('Could not save — is the server reachable?');
      }
      await update();
      saving = false;
    };
  }}
>
  <input type="hidden" name="payload" value={payloadJson} />

  <div class="flex items-baseline justify-between gap-2">
    <div class="font-mono text-label text-accent uppercase">{eyebrow}</div>
    {#if !creating}
      <div class="qty text-[11px] text-faint">/{slug}</div>
    {/if}
  </div>
  <h2 class="font-display mt-1 text-display leading-tight">{heading}</h2>

  {#if form?.message}
    <Card tone="warning" size="sm" class="mt-3 text-[13.5px]">{form.message}</Card>
  {/if}

  <!-- Metadata -->
  <section class="mt-5 grid gap-3">
    <Field label="Title">
      <Input bind:value={title} oninput={refreshSlug} required />
    </Field>

    {#if creating}
      <Field
        label="Web address"
        hint="/r/{slug || '…'} — permanent once saved. Printed QR codes point at it."
        error={slugNotice}
      >
        <Input
          mono
          bind:value={slug}
          oninput={() => (slugTouched = true)}
          pattern="[a-z0-9][a-z0-9-]*"
          required
        />
      </Field>
    {/if}

    <div class="grid gap-3 sm:grid-cols-2">
      <Field label="Category">
        <Select bind:value={category} options={CATEGORY_ORDER.map((c) => ({ value: c, label: c }))} />
      </Field>
      <Field label="Source">
        <Input bind:value={source} />
      </Field>
    </div>

    <Field label="Meta line">
      <Input bind:value={meta} />
    </Field>

    <div class="grid gap-3 sm:grid-cols-2">
      <Field label="Base yield">
        <Input type="number" min={1} mono bind:value={base_yield} />
      </Field>
      <Field label="Yield word">
        <Input bind:value={yield_word} />
      </Field>
    </div>

    {#if risks.length || methodRisks.length}
      <Card tone="warning" size="sm" class="text-[13.5px]" data-testid="gf-warning">
        <!-- The gate came off this warning so it would appear while the recipe is being
             typed rather than only after the box is ticked — and the sentence stayed as
             it was, so an unticked recipe was told it was "marked GF". -->
        {gf ? 'Marked GF but these' : 'These'} may hide gluten: {risks
          .concat(methodRisks.map((r) => `step ${r.step + 1}`))
          .join(' · ')}. Check labels or swap (soy sauce → GF tamari).
      </Card>
    {/if}

    <div class="flex flex-wrap items-center gap-x-5 gap-y-1 pt-1">
      <Checkbox bind:checked={gf} label="Gluten-free" />
      <Checkbox bind:checked={noscale} label="Doesn't scale" />
      <Checkbox bind:checked={draft} label="Keep as draft" />
      {#if isPrivate}
        <span
          class="self-center rounded-chip border border-accent px-2.5 py-1 font-mono text-label text-accent uppercase"
          title="Drafted from a library book — stays in the app, never in master.md or the printed cards"
        >
          private · not exported
        </span>
      {/if}
    </div>

    {#if !creating}
      <Field label="Version label (optional)">
        <Input placeholder="e.g. overnight" bind:value={label} />
      </Field>

      <Field label="Tags" as="group">
        <div class="flex flex-wrap items-center gap-2">
          {#each tags as tag, i (tag)}
            <span
              class="inline-flex items-center gap-1.5 rounded-chip border border-primary bg-card px-3 py-1.5 font-mono text-label text-ink-accent uppercase"
              animate:flip={FLIP}
              transition:settle
            >
              {tag}
              <button
                type="button"
                aria-label="Remove tag {tag}"
                class="inline-flex text-accent"
                onclick={() => tags.splice(i, 1)}
              >
                <Icon name="x" size={12} />
              </button>
            </span>
          {/each}
          <Input
            aria-label="Add tag"
            placeholder="+ tag"
            shape="chip"
            bind:value={newTag}
            class="w-[8rem] min-h-[38px] text-[13px]"
            onkeydown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                addTag();
              }
            }}
            onblur={addTag}
          />
        </div>
      </Field>

      <Field label="Notebook pages" as="group">
        <div class="grid gap-1">
          {#each pages as p, i (p)}
            <div class="flex items-center gap-2" animate:flip={FLIP} transition:settle>
              <Input type="number" min={1} mono aria-label="Page number" bind:value={p.page_number} class="w-[5.5rem]" />
              <Input aria-label="Notebook section" placeholder="section (e.g. Sauces)" bind:value={p.section} class="flex-1" />
              <Button
                variant="outline"
                tone="accent"
                icon="x"
                aria-label="Remove page"
                onclick={() => pages.splice(i, 1)}
              />
            </div>
          {/each}
          <div>
            <Button variant="outline" icon="plus" onclick={() => pages.push({ page_number: 1, section: null })}>
              notebook page
            </Button>
          </div>
        </div>
      </Field>
    {/if}
  </section>

  <!-- Ingredients -->
  <h3 class={SECTION}>
    Ingredients
    <span class="text-[10px] normal-case text-faint">amount 0 = to taste</span>
  </h3>
  <ul class="mt-2 grid list-none gap-2 p-0">
    {#each ingredients as ing, i (ing)}
      <li animate:flip={FLIP} transition:settle>
        <Card size="sm">
          <div class="flex gap-2">
            <Input
              type="number"
              step="0.001"
              min={0}
              mono
              aria-label="Amount"
              bind:value={ing.amount}
              class="w-[5.5rem] shrink-0"
            />
            <Select bind:value={ing.unit} mono aria-label="Unit" class="w-[5.5rem] shrink-0">
              {#each ALLOWED_UNITS as u (u)}
                <option value={u}>{u === '' ? '—' : u}</option>
              {/each}
            </Select>
            <Input aria-label="Name" placeholder="ingredient" bind:value={ing.name} class="min-w-0 flex-1" />
            {#if riskyNames.has(ing.name)}
              <span
                class="shrink-0 self-center font-mono text-[10px] tracking-widest text-accent uppercase"
                data-testid="gf-row-marker"
                title="check the label for gluten">gf?</span
              >
            {/if}
          </div>
          <div class="mt-2 flex flex-wrap gap-2">
            <Input
              aria-label="Section"
              placeholder="section (optional)"
              bind:value={ing.section}
              class="min-w-0 flex-1 text-[13px]"
            />
            <Input
              aria-label="Note"
              placeholder="note (optional)"
              bind:value={ing.note}
              class="min-w-0 flex-1 text-[13px]"
            />
            <div class="flex shrink-0 gap-1">
              <Button variant="outline" tone="quiet" icon="arrow-up" aria-label="Move up" onclick={() => move(ingredients, i, -1)} />
              <Button variant="outline" tone="quiet" icon="arrow-down" aria-label="Move down" onclick={() => move(ingredients, i, 1)} />
              <Button variant="outline" tone="accent" icon="x" aria-label="Remove ingredient" onclick={() => ingredients.splice(i, 1)} />
            </div>
          </div>
        </Card>
      </li>
    {/each}
  </ul>
  <div class="mt-2">
    <Button variant="outline" icon="plus" onclick={addIngredient}>ingredient</Button>
  </div>

  <!-- Steps -->
  <h3 class={SECTION}>Method</h3>
  <ol class="mt-2 grid list-none gap-2 p-0">
    {#each steps as step, i (step)}
      <li animate:flip={FLIP} transition:settle>
        <Card size="sm">
          <div class="flex gap-2">
            <span
              class="mt-1 flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-chip border border-primary font-mono text-[12px] text-primary"
            >
              {i + 1}
            </span>
            <Textarea
              aria-label="Step {i + 1}"
              rows={2}
              placeholder="step text — **Lead-in:** supported"
              bind:value={step.text}
              class="min-w-0 flex-1"
            />
          </div>
          <div class="mt-2 flex items-center gap-2">
            <span class="font-mono text-[10.5px] text-faint uppercase tracking-widest">timer (s)</span>
            <Input type="number" min={0} mono aria-label="Timer seconds" bind:value={step.timer_seconds} class="w-[6rem]" />
            <div class="ml-auto flex shrink-0 gap-1">
              <Button variant="outline" tone="quiet" icon="arrow-up" aria-label="Move up" onclick={() => move(steps, i, -1)} />
              <Button variant="outline" tone="quiet" icon="arrow-down" aria-label="Move down" onclick={() => move(steps, i, 1)} />
              <Button variant="outline" tone="accent" icon="x" aria-label="Remove step" onclick={() => steps.splice(i, 1)} />
            </div>
          </div>
        </Card>
      </li>
    {/each}
  </ol>
  <div class="mt-2">
    <Button variant="outline" icon="plus" onclick={addStep}>step</Button>
  </div>

  <!-- Notes -->
  <h3 class={SECTION}>Notes</h3>
  <ul class="mt-2 grid list-none gap-2 p-0">
    {#each notes as _, i (i)}
      <li class="flex gap-2">
        <Input
          aria-label="Note {i + 1}"
          placeholder="note — **Lead-in:** supported"
          bind:value={notes[i]}
          class="min-w-0 flex-1"
        />
        <Button variant="outline" tone="accent" icon="x" aria-label="Remove note" onclick={() => notes.splice(i, 1)} />
      </li>
    {/each}
  </ul>
  <div class="mt-2">
    <Button variant="outline" icon="plus" onclick={addNote}>note</Button>
  </div>

  <!-- Actions -->
  <div class="mt-8 flex flex-wrap gap-2">
    <Button type="submit" variant="primary" size="lg" loading={saving} class="flex-1">
      {saving ? 'Saving…' : submitLabel}
    </Button>
    <Button
      type="submit"
      formaction="?/translate"
      variant="outline"
      tone="accent"
      size="lg"
      icon="swap"
      disabled={saving}
      onclick={() => (translating = true)}
      title="Rewrite this recipe in English. Amounts stay exactly as they are."
    >
      English
    </Button>
    <Button variant="outline" size="lg" href={cancelHref}>Cancel</Button>
  </div>
</form>
