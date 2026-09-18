<script lang="ts">
  import { page } from '$app/state';
  import Button from '$lib/components/ui/Button.svelte';

  const status = $derived(page.status);
  const title = $derived(
    status === 404 ? 'No such page.' : status >= 500 ? 'The server is not answering.' : 'Something went wrong.'
  );
  const hint = $derived(
    status === 404
      ? 'A recipe card QR always points at a slug that exists, so this is probably a typo.'
      : status >= 500
        ? 'Recipes you have opened before still work offline. Everything else needs the server back.'
        : (page.error?.message ?? '')
  );
</script>

<svelte:head>
  <title>{status} — The Sharp Edge</title>
</svelte:head>

<section class="pt-12 text-center" data-testid="error-page">
  <div class="font-display text-[clamp(56px,14vw,96px)] leading-none text-line">
    {status}
  </div>
  <h2 class="font-display mt-2 text-display text-ink">{title}</h2>
  {#if hint}
    <p class="mx-auto mt-2 max-w-[44ch] text-[14.5px] text-faint">{hint}</p>
  {/if}
  <div class="mt-6 flex flex-wrap justify-center gap-2">
    <Button variant="primary" icon="arrow-left" href="/">all recipes</Button>
    <Button variant="outline" tone="quiet" onclick={() => location.reload()}>try again</Button>
  </div>
</section>
