<script lang="ts">
  /** A loading placeholder (`.skeleton` in tokens.css — the one shimmer that is a
   *  state, not a transition). One block by default; `lines` stacks several, the
   *  last one shorter, the way a paragraph ends. */
  let { lines = 1, class: cls = 'h-16' }: { lines?: number; class?: string } = $props();
</script>

{#if lines > 1}
  <div class="grid gap-2" aria-hidden="true">
    {#each Array.from({ length: lines }) as _, i (i)}
      <div class="skeleton {cls} {i === lines - 1 ? 'w-11/12' : ''}"></div>
    {/each}
  </div>
{:else}
  <div class="skeleton {cls}" aria-hidden="true"></div>
{/if}
