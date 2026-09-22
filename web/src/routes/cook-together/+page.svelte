<script lang="ts">
  import { goto } from '$app/navigation';
  import { onDestroy, onMount } from 'svelte';
  import { clockLabel, currentEntry, orchestrate } from '$lib/orchestrate';
  import { keepAwake, type WakeLockHandle } from '$lib/wakelock';
  import Card from '$lib/components/ui/Card.svelte';
  import Chip from '$lib/components/ui/Chip.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import { gfRisks, scanSteps } from '$lib/gf';
  import Input from '$lib/components/ui/Input.svelte';

  let { data } = $props();

  // A wake-locked cook screen for up to three dishes that warned about none of them.
  // The loader already holds every recipe in full, and a cook working from this timeline
  // may never open the recipe pages that do warn (CLAUDE.md §1). Named per dish, because
  // three ingredient lists are on screen and "soy sauce" is not enough to act on.
  const risky = $derived(
    data.selected
      // The method too: this page holds every step of every dish and read none of them.
      .map((r) => ({
        title: r.title,
        names: gfRisks(r.current_version.ingredients).concat(
          scanSteps(r.current_version.steps ?? []).map((m) => `step ${m.step + 1}`)
        )
      }))
      .filter((r) => r.names.length > 0)
  );

  const timeline = $derived(
    orchestrate(
      data.selected.map((r) => ({
        slug: r.slug,
        title: r.title,
        steps: r.current_version.steps
      }))
    )
  );

  // target time: default = now + total cook + 5 min of headroom
  let targetInput = $state('');
  let now = $state(Date.now());
  let ticker: ReturnType<typeof setInterval> | undefined;
  let wake: WakeLockHandle | null = null;
  let checked = $state<Set<number>>(new Set());

  onMount(() => {
    const def = new Date(Date.now() + (timeline.totalSeconds + 300) * 1000);
    targetInput = `${String(def.getHours()).padStart(2, '0')}:${String(def.getMinutes()).padStart(2, '0')}`;
    ticker = setInterval(() => (now = Date.now()), 15_000);
    wake = keepAwake();
  });
  onDestroy(() => {
    clearInterval(ticker);
    wake?.release();
  });

  const targetMs = $derived.by(() => {
    if (!targetInput) return Date.now();
    const [h, m] = targetInput.split(':').map(Number);
    const d = new Date();
    d.setHours(h, m, 0, 0);
    if (d.getTime() < Date.now() - 60_000) d.setDate(d.getDate() + 1); // tomorrow
    return d.getTime();
  });

  const nowIndex = $derived(currentEntry(timeline, targetMs, now));

  function toggleSlug(slug: string) {
    const current = data.selected.map((r) => r.slug);
    const next = current.includes(slug)
      ? current.filter((s) => s !== slug)
      : [...current, slug].slice(0, 3);
    goto(`/cook-together?slugs=${next.join(',')}`, { invalidateAll: true, noScroll: true });
  }

  // one colour per dish so a glance down the timeline tells them apart; three is the
  // maximum a cook can hold, and three is what the palette has to spare
  const HUES = ['text-ink-accent', 'text-accent', 'text-primary'];
  const hueOf = $derived(
    new Map(data.selected.map((r, i) => [r.slug, HUES[i % HUES.length]]))
  );
  const hueClass = (slug: string) => hueOf.get(slug) ?? 'text-faint';
  const labelCls = 'font-mono text-[10.5px] uppercase tracking-widest';
</script>

<svelte:head>
  <title>Cook together — The Sharp Edge</title>
</svelte:head>

<section class="pt-7 pb-16">
  <div class="{labelCls} text-accent">Orchestrated cook</div>
  <h2 class="font-display mt-1 text-display leading-tight">Cook together</h2>
  <p class="mt-1 text-[13.5px] text-faint">
    Pick up to three dishes and a plating time — one interleaved timeline walks everything
    backward so it all lands together.
  </p>

  <!-- recipe picker -->
  <div class="mt-4 flex flex-wrap gap-2">
    {#each data.recipes as r (r.slug)}
      {@const on = data.selected.some((s) => s.slug === r.slug)}
      <Chip tone="quiet" selected={on} onclick={() => toggleSlug(r.slug)}>{r.title}</Chip>
    {/each}
  </div>

  {#if data.selected.length >= 2}
    <label class="mt-5 flex items-center gap-3">
      <span class="{labelCls} text-primary">Plates hit the table at</span>
      <Input type="time" bind:value={targetInput} mono class="w-auto text-[16px]" />
    </label>

    {#if risky.length}
      <Card tone="warning" size="sm" class="mt-4 text-[12.5px]" data-testid="together-gf-risks">
        <Icon name="alert" size={16} />
        check the label for gluten —
        {#each risky as r, i (r.title)}{i > 0 ? ' · ' : ' '}{r.title}: {r.names
            .map((n) => n.split(',')[0])
            .join(', ')}{/each}
      </Card>
    {/if}

    <ol class="mt-5 list-none border-l-2 border-line p-0 pl-0" data-testid="timeline">
      {#each timeline.entries as entry, i (i)}
        {@const done = checked.has(i)}
        {@const live = i === nowIndex}
        <li
          class="relative mb-1 ml-[-2px] border-l-2 py-2 pl-4 {live ? 'border-accent' : 'border-transparent'}"
          class:opacity-45={done}
        >
          <button
            class="flex w-full items-baseline gap-3 text-left"
            onclick={() => {
              const next = new Set(checked);
              if (done) next.delete(i);
              else next.add(i);
              checked = next;
            }}
          >
            <span class="qty min-w-[7ch] shrink-0 text-[13px] {live ? 'text-accent' : 'text-faint'}">
              {clockLabel(targetMs, entry.startOffset)}
            </span>
            <span class="min-w-0 flex-1">
              <span class="{labelCls} {hueClass(entry.slug)}">{entry.title}</span>
              <span class="block text-[14.5px] text-ink" class:line-through={done}>
                {entry.text.replace(/\*\*/g, '')}
              </span>
            </span>
            {#if entry.timed}
              <span class="qty shrink-0 text-[11px] text-faint">
                {Math.round(entry.durationSeconds / 60)} min
              </span>
            {/if}
          </button>
        </li>
      {/each}
    </ol>
    <p class="mt-2 text-[12.5px] text-faint">
      Untimed steps are estimated at 3 minutes — the ochre line tracks where you should be.
    </p>
  {:else}
    <p class="mt-5 text-[13.5px] text-faint">Pick at least two dishes to build a timeline.</p>
  {/if}
</section>
