<script lang="ts">
  import { enhance } from '$app/forms';
  import type { ActionData, PageData } from './$types';
  import { EQUIPMENT_KINDS } from '$lib/equipment';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Checkbox from '$lib/components/ui/Checkbox.svelte';
  import Field from '$lib/components/ui/Field.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Select from '$lib/components/ui/Select.svelte';

  let { data, form }: { data: PageData; form: ActionData } = $props();
  let name = $state('');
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
    </div>
    <Checkbox name="gf_dedicated" label="GF only — never touches gluten" />
    <div><Button type="submit" variant="primary" icon="plus">add</Button></div>
  </form>
</Card>
