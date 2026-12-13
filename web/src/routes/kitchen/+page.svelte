<script lang="ts">
  import { enhance } from '$app/forms';
  import type { ActionData, PageData } from './$types';
  import { EQUIPMENT_KINDS } from '$lib/equipment';
  import { whatsGood } from '$lib/season';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Checkbox from '$lib/components/ui/Checkbox.svelte';
  import Field from '$lib/components/ui/Field.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Select from '$lib/components/ui/Select.svelte';

  let { data, form }: { data: PageData; form: ActionData } = $props();
  let name = $state('');
  let pantryText = $state('');
  // The device clock and the default region: no setting until someone lives elsewhere.
  const inSeason = whatsGood(new Date().getMonth() + 1);
</script>

<svelte:head><title>Kitchen · The Sharp Edge</title></svelte:head>

<h2 class="font-display text-display text-ink">Your gear</h2>
<p class="mt-1 text-body text-faint">
  Mark a piece <span class="font-mono text-[11px] tracking-widest uppercase">GF only</span> if it
  never touches gluten. Shared boards, colanders, toasters and spoons are what a recipe page
  warns a celiac about.
</p>

{#if form?.message}
  <Card tone="warning" size="sm" class="mt-4" data-testid="kitchen-error">{form.message}</Card>
{/if}

<ul class="mt-6 list-none p-0" data-testid="gear">
  {#each data.gear as piece (piece.id)}
    <li class="flex items-center justify-between gap-3 border-b border-line py-3">
      <div class="min-w-0">
        <div class="text-body text-ink">{piece.name}</div>
        <div class="mt-0.5 font-mono text-[11px] tracking-widest text-faint uppercase">{piece.kind}</div>
      </div>
      <div class="flex shrink-0 items-center gap-2">
        <form method="POST" action="?/dedicate" use:enhance>
          <input type="hidden" name="id" value={piece.id} />
          <input type="hidden" name="gf_dedicated" value={String(!piece.gf_dedicated)} />
          <Button
            type="submit"
            variant={piece.gf_dedicated ? 'primary' : 'outline'}
            tone="quiet"
            aria-pressed={piece.gf_dedicated}
            data-testid="dedicate-{piece.name}"
          >
            {piece.gf_dedicated ? 'GF only' : 'shared'}
          </Button>
        </form>
        <form method="POST" action="?/remove" use:enhance>
          <input type="hidden" name="id" value={piece.id} />
          <Button type="submit" variant="outline" tone="accent" icon="x" aria-label="Remove {piece.name}" />
        </form>
      </div>
    </li>
  {:else}
    <li class="py-4 text-body text-faint">Nothing recorded yet.</li>
  {/each}
</ul>

<Card class="mt-6">
  <form
    method="POST"
    action="?/add"
    use:enhance={() =>
      async ({ update }) => {
        await update();
        name = '';
      }}
    class="flex flex-col gap-3"
    data-testid="add-gear"
  >
    <div class="flex flex-wrap gap-3">
      <Field label="Kind">
        <Select name="kind" value="tool">
          {#each EQUIPMENT_KINDS as k (k)}
            <option value={k}>{k}</option>
          {/each}
        </Select>
      </Field>
      <Field label="Name" class="min-w-0 flex-1">
        <Input name="name" bind:value={name} placeholder="colander, cutting board…" maxlength={120} />
      </Field>
      <Field label="Litres" class="w-24">
        <Input name="litres" inputmode="decimal" placeholder="5.5" />
      </Field>
    </div>
    <Checkbox name="gf_dedicated" label="GF only — never touches gluten" />
    <div><Button type="submit" variant="primary" icon="plus">add</Button></div>
  </form>
</Card>

<h2 class="mt-10 font-display text-display text-ink">In the house</h2>
<p class="mt-1 text-body text-faint">What you have on hand. Home can sort recipes by how little you'd need to buy.</p>

<ul class="mt-4 flex list-none flex-wrap gap-2 p-0" data-testid="pantry">
  {#each data.pantry as item (item.key)}
    <li>
      <form method="POST" action="?/unstock" use:enhance class="inline">
        <input type="hidden" name="key" value={item.key} />
        <button
          type="submit"
          class="inline-flex min-h-11 items-center gap-1 rounded-full border border-line bg-card px-3 text-body text-ink hover:border-primary"
          aria-label="Remove {item.name}"
        >
          {item.name}<span aria-hidden="true" class="text-faint">×</span>
        </button>
      </form>
    </li>
  {:else}
    <li class="py-2 text-body text-faint">Nothing recorded yet.</li>
  {/each}
</ul>

<form
  method="POST"
  action="?/stock"
  use:enhance={() =>
    async ({ update }) => {
      await update();
      pantryText = '';
    }}
  class="mt-4 flex gap-3"
  data-testid="add-pantry"
>
  <Input name="names" bind:value={pantryText} placeholder="eggs, butter, flour" class="min-w-0 flex-1" />
  <Button type="submit" variant="primary" icon="plus">add</Button>
</form>

{#if data.canMake.length}
  <h3 class="mt-8 border-b border-line pb-1 font-mono text-label text-primary uppercase">What you can make</h3>
  <ul class="mt-2 list-none p-0" data-testid="can-make">
    {#each data.canMake as r (r.slug)}
      <li class="border-b border-line py-2">
        <a href="/r/{r.slug}" class="text-body text-ink hover:text-primary">{r.title}</a>
        <div class="font-mono text-[11px] {r.missing ? 'text-faint' : 'text-ink-accent'}">
          {r.missing ? `need ${r.missing_names.join(', ')}` : "everything's here"}
        </div>
      </li>
    {/each}
  </ul>
{/if}

{#if inSeason.length}
  <h3 class="mt-8 border-b border-line pb-1 font-mono text-label text-primary uppercase">In season now</h3>
  <p class="mt-2 text-body text-ink" data-testid="in-season">{inSeason.join(' · ')}</p>
{/if}

