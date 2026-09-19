<script lang="ts">
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';

  let { data } = $props();

  const labelCls = 'font-mono text-[10.5px] uppercase tracking-widest';
</script>

<svelte:head>
  <title>Admin — The Sharp Edge</title>
</svelte:head>

<section class="pt-7 pb-16">
  <div class="{labelCls} text-accent">Housekeeping</div>
  <h2 class="font-display mt-1 text-display leading-tight">Admin</h2>

  <!-- GF audit -->
  <Card class="mt-4">
    <h3 class="{labelCls} text-primary">Hidden-gluten audit</h3>
    {#if !data.audit}
      <p class="mt-2 text-[13.5px] text-faint">Audit unavailable (API or token).</p>
    {:else}
      {#if data.audit.warnings.length === 0}
        <p class="mt-2 inline-flex items-center gap-1.5 text-[14px] text-ink-accent" data-testid="gf-clean">
          <Icon name="check" size={16} /> No GF-flagged recipe contains a hidden-gluten risk.
        </p>
      {:else}
        {#each data.audit.warnings as w (w.slug)}
          <Card tone="warning" size="sm" class="mt-2">
            <a href="/r/{w.slug}" class="text-[14.5px] font-medium text-accent no-underline">{w.title}</a>
            <ul class="mt-1 list-none p-0 text-[13px] text-ink">
              {#each w.risks as risk, ri (ri)}
                <li>· {risk.ingredient} — {risk.why}</li>
              {/each}
            </ul>
          </Card>
        {/each}
      {/if}
      {#if data.audit.reference?.length}
        <p class="mt-3 text-[13px] text-faint" data-testid="gf-reference">
          Not audited — reference cards, not meals:
          {#each data.audit.reference as r, i (r.slug)}
            {i > 0 ? ' · ' : ''}<a href="/r/{r.slug}" class="text-ink-accent">{r.title}</a>
          {/each}
        </p>
      {/if}
      {#if data.audit.candidates.length}
        <p class="mt-3 text-[13px] text-faint">
          Possibly GF but unflagged:
          {#each data.audit.candidates as c, i (c.slug)}
            {i > 0 ? ' · ' : ''}<a href="/r/{c.slug}" class="text-ink-accent">{c.title}</a>
          {/each}
        </p>
      {/if}
      <p class="mt-2 text-[12px] text-faint">{data.audit.ok} recipes look consistent.</p>
    {/if}
  </Card>

  <!-- library / rag status -->
  <Card class="mt-4">
    <h3 class="{labelCls} text-primary">Library</h3>
    <p class="mt-2 text-[13.5px] text-faint">
      shelf {data.library?.mounted ? `mounted · ${data.library.books.length} items` : 'not mounted'} ·
      rag-api {data.library?.rag_health?.ok ? 'healthy' : 'unreachable'} ·
      photo import {data.health?.photo_import ? 'enabled' : 'off (no Anthropic key)'}
    </p>
    <p class="mt-1 text-[12px] text-faint">
      Books are ingested by Atlas from the NAS Cooking folder every 6 h.
    </p>
  </Card>

  <!-- exports -->
  <Card class="mt-4">
    <h3 class="{labelCls} text-primary">Exports</h3>
    <div class="mt-2 flex flex-wrap gap-2">
      <Button variant="outline" icon="list" href="/admin/export/master.md" download>master.md</Button>
      <Button variant="outline" icon="print" href="/admin/export/cards.pdf" download>cards.pdf</Button>
    </div>
    <p class="mt-2 text-[12px] text-faint">
      The public tier only — a recipe drafted from a library passage stays in the app.
    </p>
  </Card>

  <Card class="mt-4">
    <h3 class="{labelCls} text-primary">Design</h3>
    <p class="mt-2 text-[13.5px] text-faint">
      Every component, token and motion verb on one page — what the rest of the app is built from.
    </p>
    <div class="mt-2">
      <Button variant="outline" icon="sparkles" href="/admin/design">open the style guide</Button>
    </div>
  </Card>
</section>
