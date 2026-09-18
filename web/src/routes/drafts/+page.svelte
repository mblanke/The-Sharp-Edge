<script lang="ts">
  import { enhance } from '$app/forms';
  import { notify } from '$lib/toast';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Field from '$lib/components/ui/Field.svelte';
  import Textarea from '$lib/components/ui/Textarea.svelte';

  let { data, form } = $props();
  let importing = $state(false);
  let urls = $state('');
  const result = $derived(form && 'result' in form ? form.result : null);
</script>

<svelte:head><title>Drafts — The Sharp Edge</title></svelte:head>

<section class="pt-7 pb-10">
  <div class="font-mono text-label text-accent uppercase">Review queue</div>
  <h2 class="font-display mt-1 text-display leading-tight">Drafts</h2>
  <p class="mt-1 text-[13.5px] text-faint">
    Imported and half-finished recipes wait here, out of the index and the exports, until you open one and save it without the draft flag.
  </p>

  <form
    method="POST"
    action="?/import"
    class="mt-6 grid gap-2"
    use:enhance={() => {
      importing = true;
      return async ({ result, update }) => {
        await update({ reset: false });
        importing = false;
        if (result.type === 'success') {
          urls = '';
          const r = (result.data as { result: { created: unknown[]; failed: unknown[] } }).result;
          notify.ok(`${r.created.length} imported as drafts${r.failed.length ? `, ${r.failed.length} failed` : ''}`);
        } else if (result.type === 'failure') {
          notify.error(String((result.data as { message?: string })?.message ?? 'Import failed'));
        } else if (result.type === 'error') {
          notify.error('Could not reach the server');
        }
      };
    }}
  >
    <Field label="Import a list of links" hint="one recipe page per line, up to 50">
      <Textarea
        id="urls"
        name="urls"
        bind:value={urls}
        rows={4}
        placeholder="https://…"
        disabled={importing}
      />
    </Field>
    <div>
      <Button type="submit" variant="primary" size="lg" loading={importing} disabled={!urls.trim()} data-testid="batch-import">
        {importing ? 'importing… (a few seconds per link)' : 'import as drafts'}
      </Button>
    </div>
  </form>

  {#if result?.failed.length}
    <Card tone="warning" size="sm" class="mt-3 text-[13px]" data-testid="import-failed">
      <ul class="list-none p-0">
        {#each result.failed as f (f.item)}
          <li class="py-0.5"><span class="qty">{f.item}</span> — {f.error}</li>
        {/each}
      </ul>
    </Card>
  {/if}

  <h3 class="mt-8 border-b border-line pb-1 font-mono text-label text-primary uppercase">
    Waiting for review · {data.drafts.length}
  </h3>
  {#if data.drafts.length === 0}
    <p class="mt-4 text-[14.5px] text-faint" data-testid="drafts-empty">Nothing to review.</p>
  {:else}
    <ul class="list-none p-0" data-testid="drafts-list">
      {#each data.drafts as d (d.slug)}
        <li class="flex min-h-[52px] items-center gap-3 border-b border-dashed border-line">
          <a href="/r/{d.slug}/edit" class="min-w-0 flex-1 py-3 no-underline">
            <span class="font-display text-lg leading-tight text-ink">{d.title}</span>
            <span class="block text-[13px] text-faint">{d.category}{d.meta ? ` · ${d.meta}` : ''}</span>
          </a>
          <Button variant="outline" tone="accent" icon="edit" href="/r/{d.slug}/edit">review</Button>
        </li>
      {/each}
    </ul>
  {/if}
</section>
