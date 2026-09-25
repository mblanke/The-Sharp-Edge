<script lang="ts">
  import { enhance } from '$app/forms';
  import type { ActionData, PageData } from './$types';
  import { CONSTRAINTS, CONSTRAINT_LABELS } from '$lib/constraints';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Checkbox from '$lib/components/ui/Checkbox.svelte';
  import Field from '$lib/components/ui/Field.svelte';
  import Input from '$lib/components/ui/Input.svelte';

  let { data, form }: { data: PageData; form: ActionData } = $props();
  let name = $state('');
</script>

<svelte:head><title>Table · The Sharp Edge</title></svelte:head>

<h2 class="font-display text-display text-ink">Who you cook for</h2>
<p class="mt-1 text-body text-faint">
  A celiac here — household or guest — is what turns on the shared-gear warning on
  every recipe page. Guests are also the people a menu is composed for.
</p>

{#if form?.message}
  <Card tone="warning" size="sm" class="mt-4" data-testid="table-error">{form.message}</Card>
{/if}

<ul class="mt-6 list-none p-0" data-testid="diners">
  {#each data.diners as diner (diner.id)}
    <li class="flex items-center justify-between gap-3 border-b border-line py-3">
      <div>
        <div class="text-body text-ink">
          {diner.name}{#if !diner.household}<span class="ml-2 font-mono text-[10.5px] tracking-widest text-faint uppercase">guest</span>{/if}
        </div>
        <div class="mt-0.5 font-mono text-[11px] tracking-widest text-faint uppercase">
          {diner.constraints.length
            ? diner.constraints
                .map((c) => CONSTRAINT_LABELS[c as keyof typeof CONSTRAINT_LABELS] ?? c)
                .join(' · ')
            : 'eats everything'}
        </div>
      </div>
      <form method="POST" action="?/remove" use:enhance>
        <input type="hidden" name="id" value={diner.id} />
        <Button type="submit" variant="outline" tone="accent" icon="x" aria-label="Remove {diner.name}" />
      </form>
    </li>
  {:else}
    <li class="py-4 text-body text-faint">Nobody yet.</li>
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
    data-testid="add-diner"
  >
    <Field label="Name">
      <Input name="name" bind:value={name} placeholder="who is eating" maxlength={80} />
    </Field>
    <div class="flex flex-wrap gap-x-5 gap-y-1">
      {#each CONSTRAINTS as c (c)}
        <Checkbox name="constraints" value={c} label={CONSTRAINT_LABELS[c]} />
      {/each}
    </div>
    <Checkbox name="guest" label="Guest — not always at the table" />
    <div><Button type="submit" variant="primary" icon="plus">add</Button></div>
  </form>
</Card>
