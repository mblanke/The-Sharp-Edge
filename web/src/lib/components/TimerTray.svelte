<script lang="ts">
  import { formatDuration } from '$lib/cook';
  import { active, isDone, isRunning, remaining, timerStore, type CookTimer } from '$lib/timers';
  import Button from '$lib/components/ui/Button.svelte';
  import Ring from '$lib/components/ui/Ring.svelte';

  /** `compact` = the strip inside cook mode; otherwise the floating tray on every page. */
  let { compact = false, exclude = '' }: { compact?: boolean; exclude?: string } = $props();

  const now = timerStore.now;
  const rows = $derived(active($timerStore, $now).filter((t) => t.id !== exclude));

  function label(t: CookTimer): string {
    return `${t.title} · step ${t.step + 1}`;
  }
  function href(t: CookTimer): string {
    return `/r/${t.slug}/cook?step=${t.step + 1}`;
  }
</script>

{#if rows.length}
  <div
    class={compact
      ? 'mx-5 mb-1 flex flex-col gap-1'
      : 'fixed inset-x-0 bottom-0 z-[60] flex flex-col gap-1 border-t border-line bg-card px-3 pt-2 pb-[max(env(safe-area-inset-bottom),8px)]'}
    role="region"
    aria-label="Running timers"
    data-testid="timer-tray"
  >
    {#each rows as t (t.id)}
      {@const done = isDone(t, $now)}
      {@const left = remaining(t, $now)}
      <div
        class="flex min-h-[44px] items-center gap-3 rounded-field border bg-card px-3 text-[13px] {done
          ? 'border-accent'
          : 'border-line'}"
        data-testid="timer-row"
      >
        <Ring fraction={t.total ? left / t.total : 0} remaining={left} {done} size={26} stroke={9} />
        <a
          href={href(t)}
          class="min-w-0 flex-1 truncate font-mono text-label uppercase no-underline {done ? 'text-accent' : 'text-faint'}"
        >
          {label(t)}
        </a>
        <span class="qty text-[17px] {done ? 'text-accent' : ''}" aria-live={done ? 'assertive' : 'off'}>
          {done ? 'done' : formatDuration(left)}
        </span>
        {#if !done}
          <Button
            variant="outline"
            tone="quiet"
            icon={isRunning(t) ? 'pause' : 'play'}
            onclick={() => (isRunning(t) ? timerStore.pause(t.id) : timerStore.start(t.id))}
            aria-label={isRunning(t) ? `Pause ${label(t)}` : `Resume ${label(t)}`}
          />
        {/if}
        <Button
          variant="outline"
          tone="quiet"
          icon="x"
          onclick={() => timerStore.remove(t.id)}
          aria-label={`Dismiss ${label(t)}`}
        />
      </div>
    {/each}
  </div>
{/if}
