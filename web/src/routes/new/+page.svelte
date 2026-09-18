<script lang="ts">
  import { enhance } from '$app/forms';
  import RecipeForm from '$lib/components/RecipeForm.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Chip from '$lib/components/ui/Chip.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import Textarea from '$lib/components/ui/Textarea.svelte';
  import { settle } from '$lib/motion';
  import {
    CAPTURE_LANGUAGES,
    WEB_SPEECH_NOTICE,
    explainSpeechError,
    listen,
    speechBlockedReason,
    speechSupported,
    splitUtterances,
    type CaptureLanguage,
    type SpeechHandle
  } from '$lib/voice';
  import type { Ingredient, Step } from '$lib/types';

  let { data, form } = $props();

  // Dictation fills the same form the typed path uses — there is no parallel flow.
  // The review step is the entire answer to imperfect dictation, so nothing here
  // saves directly.
  let lang = $state<CaptureLanguage>('en');
  let panelOpen = $state(false);
  let listening = $state<'title' | 'category' | 'ingredients' | 'method' | null>(null);
  let handle: SpeechHandle | null = null;
  let building = $state(false);
  let captureError = $state<string | null>(null);

  let heard = $state({ title: '', category: '', ingredients: '', method: '' });
  let seed = $state<
    | { title: string; category: string; ingredients: Ingredient[]; steps: Step[] }
    | undefined
  >(undefined);
  let formKey = $state(0);

  const supported = speechSupported();
  // Checked up front so the buttons explain themselves rather than failing with a
  // bare "not-allowed" after a tap. Over plain HTTP the browser always refuses.
  const blocked = speechBlockedReason();

  function toggle(field: 'title' | 'category' | 'ingredients' | 'method') {
    if (listening === field) {
      handle?.stop();
      return;
    }
    handle?.stop();
    captureError = null;
    listening = field;
    handle = listen(
      lang,
      (text) => {
        heard[field] =
          field === 'ingredients' || field === 'method'
            ? splitUtterances(text).join('\n')
            : text;
      },
      (error) => {
        listening = null;
        handle = null;
        if (error) captureError = explainSpeechError(error);
      }
    );
    if (!handle) {
      listening = null;
      captureError = 'This browser has no speech recognition. Type the recipe instead.';
    }
  }

  async function review() {
    handle?.stop();
    building = true;
    captureError = null;
    try {
      const lines = heard.ingredients.split('\n').filter((l) => l.trim());
      const [parsed, matched] = await Promise.all([
        lines.length
          ? fetch('/api/parse/ingredients', {
              method: 'POST',
              headers: { 'content-type': 'application/json' },
              body: JSON.stringify({ lines, lang })
            }).then((r) => (r.ok ? r.json() : { ingredients: [] }))
          : Promise.resolve({ ingredients: [] }),
        heard.category.trim()
          ? fetch('/api/parse/category', {
              method: 'POST',
              headers: { 'content-type': 'application/json' },
              body: JSON.stringify({ spoken: heard.category, lang })
            }).then((r) => (r.ok ? r.json() : { category: null }))
          : Promise.resolve({ category: null })
      ]);

      seed = {
        title: heard.title.trim(),
        category: matched.category ?? '',
        ingredients: parsed.ingredients ?? [],
        steps: splitUtterances(heard.method).map((text) => ({ text }))
      };
      formKey += 1;
      panelOpen = false;
    } catch {
      captureError = 'Could not reach the parser. Type the recipe instead.';
    } finally {
      building = false;
    }
  }

  // Photo capture: the server transcribes with the local vision model; the
  // returned draft seeds the same review form dictation uses.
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
  let photoAbort: AbortController | null = null;
  let appliedDraft: unknown = null;

  function slugify(title: string): string {
    return title
      .toLowerCase()
      .normalize('NFD')
      .replace(/[̀-ͯ]/g, '')
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .slice(0, 60);
  }

  $effect(() => {
    const draft = form && 'draft' in form ? (form.draft as PhotoDraft) : null;
    if (!draft || draft === appliedDraft) return;
    appliedDraft = draft;
    seed = {
      title: draft.title ?? '',
      category: '',
      ingredients: (draft.ingredients ?? []).map((i) => ({ ...i })),
      steps: (draft.steps ?? []).map((s) => ({ ...s }))
    };
    // extra fields RecipeForm's seed also understands
    Object.assign(seed, {
      slug: draft.title ? slugify(draft.title) : '',
      meta: draft.meta ?? '',
      base_yield: draft.base_yield ?? 4,
      yield_word: draft.yield_word ?? 'servings',
      notes: draft.notes ?? []
    });
    // a passage draft carries its book · page as the source line, and arrives
    // private — corpus content stays out of the public exports
    if (form && 'source' in form && form.source) Object.assign(seed, { source: form.source });
    if (form && 'private' in form && form.private) Object.assign(seed, { private: true });
    formKey += 1;
    panelOpen = false;
  });

  const prompts = [
    { field: 'title' as const, prompt: "What's it called?", rows: 1 },
    { field: 'category' as const, prompt: 'What kind of recipe?', rows: 1 },
    { field: 'ingredients' as const, prompt: 'What goes in it?', rows: 5 },
    { field: 'method' as const, prompt: 'How do you make it?', rows: 5 }
  ];
</script>

<svelte:head>
  <title>Add a recipe — The Sharp Edge</title>
</svelte:head>

<div class="grid gap-2 pt-7">
  <a
    href="/drafts"
    class="inline-flex items-center gap-1 justify-self-end font-mono text-[10.5px] text-faint uppercase tracking-widest no-underline"
  >
    review drafts · import a list of links <Icon name="arrow-right" size={12} />
  </a>
  {#if data.photoImport}
    <form
      method="POST"
      action="?/photo"
      enctype="multipart/form-data"
      use:enhance={({ controller }) => {
        photoBusy = true;
        photoAbort = controller;
        return async ({ update }) => {
          await update({ reset: false });
          photoBusy = false;
          photoAbort = null;
        };
      }}
    >
      <label
        class="lift flex min-h-[44px] w-full cursor-pointer items-center justify-center gap-2 rounded-chip border border-accent px-4 font-mono text-label text-accent uppercase"
      >
        {#if photoBusy}
          reading the page… (first read can take a minute)
        {:else}
          <Icon name="camera" size={18} /> photograph a recipe page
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
        <Button
          variant="outline"
          tone="quiet"
          block
          class="mt-2"
          onclick={() => {
            photoAbort?.abort();
            photoAbort = null;
            photoBusy = false;
          }}
        >
          cancel
        </Button>
      {/if}
    </form>
  {/if}

  <Button
    variant="outline"
    block
    icon={panelOpen ? 'x' : 'mic'}
    onclick={() => (panelOpen = !panelOpen)}
  >
    {panelOpen ? 'close dictation' : 'dictate it instead'}
  </Button>

  {#if panelOpen}
    <div transition:settle>
      <Card class="mt-3">
        <div class="flex flex-wrap gap-2">
          {#each CAPTURE_LANGUAGES as l (l.code)}
            <Chip size="sm" tone="quiet" selected={lang === l.code} onclick={() => (lang = l.code)}>{l.name}</Chip>
          {/each}
        </div>

        {#if blocked}
          <Card tone="warning" size="sm" class="mt-2 text-[12.5px]">{blocked}</Card>
        {:else}
          <p class="mt-2 text-[11.5px] text-faint">{WEB_SPEECH_NOTICE}</p>
        {/if}

        {#each prompts as p (p.field)}
          <div class="mt-3 grid gap-1">
            <div class="flex items-center justify-between gap-2">
              <span class="font-mono text-label text-primary uppercase">{p.prompt}</span>
              <Button
                variant="outline"
                tone={listening === p.field ? 'accent' : 'default'}
                icon={listening === p.field ? 'stop' : 'mic'}
                disabled={!supported || blocked !== null}
                onclick={() => toggle(p.field)}
              >
                {listening === p.field ? 'stop' : 'speak'}
              </Button>
            </div>
            <Textarea rows={p.rows} bind:value={heard[p.field]} aria-label={p.prompt} class="bg-paper text-[14px]" />
          </div>
        {/each}

        {#if captureError}
          <p class="mt-2 text-[12.5px] text-accent">{captureError}</p>
        {/if}

        <Button
          variant="primary"
          block
          class="mt-4"
          loading={building}
          disabled={!heard.title.trim()}
          onclick={review}
        >
          {building ? 'Reading it back…' : 'Review recipe'}
        </Button>
      </Card>
    </div>
  {/if}
</div>

{#key formKey}
  <RecipeForm
    mode="create"
    initial={seed}
    {form}
    eyebrow="New recipe"
    heading={seed?.title || 'Add a recipe'}
    submitLabel="Create recipe"
    cancelHref="/"
  />
{/key}
