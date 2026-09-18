<script lang="ts">
  import type { HTMLTextareaAttributes } from 'svelte/elements';

  /** A multi-line input on the card ground. */
  let {
    value = $bindable(),
    el = $bindable(),
    class: cls = '',
    ...rest
  }: { value?: string | null; el?: HTMLTextAreaElement | null; class?: string } & Omit<
    HTMLTextareaAttributes,
    'class' | 'value'
  > = $props();
</script>

<textarea
  bind:value
  bind:this={el}
  class="w-full rounded-field border border-line bg-card px-3 py-2 text-body text-ink outline-none placeholder:text-faint focus:border-primary disabled:opacity-60 {cls}"
  {...rest}
></textarea>
