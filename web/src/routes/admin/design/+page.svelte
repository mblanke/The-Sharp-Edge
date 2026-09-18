<script lang="ts">
  import motion from '../../../../../shared/design/motion.json';
  import type from '../../../../../shared/design/type.json';
  import { ICON_NAMES } from '$lib/icons';
  import { TILE_VARIANTS } from '$lib/tile';
  import { advance, prefersReducedMotion, rippleDelays, rippleHold, settle } from '$lib/motion';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Checkbox from '$lib/components/ui/Checkbox.svelte';
  import Chip from '$lib/components/ui/Chip.svelte';
  import Drawer from '$lib/components/ui/Drawer.svelte';
  import Field from '$lib/components/ui/Field.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Ring from '$lib/components/ui/Ring.svelte';
  import Select from '$lib/components/ui/Select.svelte';
  import Skeleton from '$lib/components/ui/Skeleton.svelte';
  import Textarea from '$lib/components/ui/Textarea.svelte';
  import Tile from '$lib/components/ui/Tile.svelte';

  /** The living style guide: every component in every variant, the six verbs on
   *  demand, the type scale, the tokens in both schemes at once, the tile and the
   *  ring. It renders the real components, so it goes wrong the moment they do. */

  // --- the tokens, as the table docs/design-language.md prints them
  const TOKENS = [
    ['--paper', 'page ground'],
    ['--card', 'cards, inputs, sheets'],
    ['--line', 'borders, rules, leaders'],
    ['--ink', 'text'],
    ['--faint', 'secondary text'],
    ['--primary', 'section rules, eyebrow labels, GF badge'],
    ['--primary-deep', 'fill — filled buttons, current pill'],
    ['--ink-accent', 'text — quantities, links'],
    ['--off-white', 'text on a --primary-deep fill'],
    ['--accent', 'change: rescale, last minute, stale, GF, focus'],
    ['--accent-wash', 'quiet ochre panel'],
    ['--scrim', 'behind a sheet'],
    ['--tile', 'the Faïence motif']
  ] as const;

  const SCALE = Object.entries(type.scale) as [string, { size: string; family: string }][];

  // --- verbs on demand
  let settleKey = $state(0);
  let advanceKey = $state(0);
  let advanceDir = $state<1 | -1>(1);
  let rippling = $state(false);
  let drawerOpen = $state(false);
  let drawerSide = $state<'bottom' | 'right'>('bottom');
  let rippleTimer: ReturnType<typeof setTimeout> | undefined;

  const RIPPLE_ROWS = ['2 lb', '3 tbsp', '1 ½ tsp', '4', '¾ cup'];
  const delays = $derived(rippleDelays(RIPPLE_ROWS.length));

  function fireRipple() {
    rippling = true;
    clearTimeout(rippleTimer);
    rippleTimer = setTimeout(() => (rippling = false), rippleHold(RIPPLE_ROWS.length));
  }

  // --- a ring that actually runs, so `ring` can be watched rather than described
  let ringSeconds = $state(90);
  let ringTimer: ReturnType<typeof setInterval> | undefined;
  function runRing() {
    clearInterval(ringTimer);
    ringSeconds = 90;
    ringTimer = setInterval(() => {
      ringSeconds -= 5;
      if (ringSeconds <= 0) {
        ringSeconds = 0;
        clearInterval(ringTimer);
      }
    }, 250);
  }

  // --- component state toggles
  let checked = $state(true);
  let chipSelected = $state(true);
  let fieldValue = $state('');
  let fieldError = $state<string | null>(null);
  let selectValue = $state('cup');

  const BUTTON_VARIANTS = ['primary', 'secondary', 'ghost', 'outline'] as const;
  const BUTTON_TONES = ['default', 'accent', 'quiet'] as const;

  const reduced = $derived(typeof window !== 'undefined' && prefersReducedMotion());

  const H = 'mt-12 border-b-2 border-ink pb-1 font-display text-title text-ink';
  const SUB = 'mt-6 font-mono text-label uppercase text-primary';
</script>

<svelte:head>
  <title>Design — The Sharp Edge</title>
</svelte:head>

<section class="wide pt-7 pb-24">
  <div class="font-mono text-label text-accent uppercase">Housekeeping</div>
  <h2 class="font-display mt-1 text-display leading-tight">The design language</h2>
  <p class="mt-1 max-w-[56ch] text-[13.5px] text-faint">
    Every component, token and motion verb the app is built from, rendered by the same
    code the app renders. The spec is <span class="qty">docs/design-language.md</span>; the
    parts a build can check are <span class="qty">shared/design/</span>.
  </p>
  {#if reduced}
    <Card tone="warning" size="sm" class="mt-3 text-[13px]" data-testid="reduced-notice">
      This device asks for reduced motion, so every verb below is showing its reduced form.
    </Card>
  {/if}

  <!-- ─── tokens, both schemes at once ─────────────────────────────────────── -->
  <h3 class={H}>Tokens</h3>
  <p class="mt-2 text-[13px] text-faint">
    The same swatches under <span class="qty">data-theme</span> light and dark. Ochre is the
    only warm thing on either side.
  </p>
  <div class="mt-4 grid gap-4 sm:grid-cols-2" data-testid="token-table">
    {#each ['light', 'dark'] as scheme (scheme)}
      <div data-theme={scheme} class="rounded-card border border-line bg-paper p-4">
        <div class="font-mono text-label text-accent uppercase">{scheme === 'light' ? 'daylight' : 'evening kitchen'}</div>
        <ul class="mt-2 list-none p-0">
          {#each TOKENS as [name, role] (name)}
            <li class="flex items-center gap-3 border-b border-dashed border-line py-1.5 last:border-0">
              <span
                class="h-7 w-7 shrink-0 rounded-md border border-line"
                style:background="var({name})"
                aria-hidden="true"
              ></span>
              <span class="qty w-[8.5rem] shrink-0 text-[11px]">{name}</span>
              <span class="min-w-0 text-[12px] text-faint">{role}</span>
            </li>
          {/each}
        </ul>
        <div class="mt-3 flex flex-wrap gap-2">
          <Button variant="primary">filled</Button>
          <Button variant="outline">outline</Button>
          <Chip selected>pill</Chip>
          <span class="qty self-center">1 ½ cup</span>
        </div>
      </div>
    {/each}
  </div>

  <!-- ─── type ─────────────────────────────────────────────────────────────── -->
  <h3 class={H}>Type</h3>
  <p class="mt-2 text-[13px] text-faint">
    Compact sizes; from 744 px body, lead and title come up a step. Every number is mono.
  </p>
  <ul class="mt-4 list-none p-0" data-testid="type-scale">
    {#each SCALE as [name, entry] (name)}
      <li class="flex flex-wrap items-baseline gap-x-4 border-b border-dashed border-line py-3">
        <span class="qty w-[5rem] shrink-0 text-[11px] text-faint">{name}</span>
        <span class="qty w-[11rem] shrink-0 text-[11px]">{entry.size}</span>
        <span
          class="min-w-0 flex-1 {name === 'label' ? 'font-mono uppercase tracking-[0.12em]' : ''} {entry.family ===
          'display'
            ? 'font-display'
            : entry.family === 'mono'
              ? 'font-mono'
              : ''}"
          style:font-size={entry.size}
        >
          Bring to a simmer
        </span>
      </li>
    {/each}
  </ul>
  <p class="mt-3 text-[13px] text-faint">
    Dotted leaders — the row shape shared by the recipe, the cook panel, the list, the
    widget and the print card:
  </p>
  <ul class="mt-2 list-none p-0">
    <li class="flex items-baseline gap-2 text-body">
      <span>sweet Hungarian paprika</span>
      <span class="leader-dots flex-1" aria-hidden="true"></span>
      <span class="qty shrink-0">3 tbsp</span>
    </li>
    <li class="flex items-baseline gap-2 text-body">
      <span>black pepper</span>
      <span class="leader-dots flex-1" aria-hidden="true"></span>
      <span class="qty shrink-0">—</span>
    </li>
  </ul>

  <!-- ─── motion ───────────────────────────────────────────────────────────── -->
  <h3 class={H}>The six verbs</h3>
  <p class="mt-2 text-[13px] text-faint">
    Nothing else animates. Each is read from <span class="qty">shared/design/motion.json</span>
    and honours reduced motion.
  </p>

  <div class="mt-4 grid gap-4 sm:grid-cols-2" data-testid="verbs">
    <Card>
      <div class="flex items-baseline justify-between gap-2">
        <span class="font-mono text-label text-primary uppercase">settle</span>
        <span class="qty text-[11px] text-faint">{motion.verbs.settle.duration_ms} ms</span>
      </div>
      <p class="mt-1 text-[12.5px] text-faint">{motion.verbs.settle.use}</p>
      <div class="mt-3 h-[72px]">
        {#key settleKey}
          <div transition:settle>
            <Card tone="paper" size="sm">A card's content arriving.</Card>
          </div>
        {/key}
      </div>
      <Button class="mt-2" onclick={() => settleKey++} data-testid="fire-settle">again</Button>
    </Card>

    <Card>
      <div class="flex items-baseline justify-between gap-2">
        <span class="font-mono text-label text-primary uppercase">ripple</span>
        <span class="qty text-[11px] text-faint">
          {motion.verbs.ripple.duration_ms} ms · {motion.verbs.ripple.stagger_ms} ms apart
        </span>
      </div>
      <p class="mt-1 text-[12.5px] text-faint">{motion.verbs.ripple.use}</p>
      <ul class="mt-3 list-none p-0">
        {#each RIPPLE_ROWS as amount, i (i)}
          <li class="flex items-baseline gap-2 text-[13px]">
            <span class="text-faint">ingredient {i + 1}</span>
            <span class="leader-dots flex-1" aria-hidden="true"></span>
            <span class="qty shrink-0" class:flash={rippling} style:--ripple-delay="{delays[i]}ms">{amount}</span>
          </li>
        {/each}
      </ul>
      <Button class="mt-2" onclick={fireRipple} data-testid="fire-ripple">rescale</Button>
    </Card>

    <Card>
      <div class="flex items-baseline justify-between gap-2">
        <span class="font-mono text-label text-primary uppercase">advance</span>
        <span class="qty text-[11px] text-faint">{motion.verbs.advance.duration_ms} ms</span>
      </div>
      <p class="mt-1 text-[12.5px] text-faint">{motion.verbs.advance.use}</p>
      <div class="mt-3 h-[72px] overflow-hidden">
        {#key advanceKey}
          <div in:advance={{ direction: advanceDir }}>
            <div class="font-display text-[34px] leading-none text-accent">
              {(((advanceKey % 6) + 6) % 6) + 1}<span class="text-[0.45em] text-faint">/6</span>
            </div>
            <p class="text-[14px] text-ink">Step {(((advanceKey % 6) + 6) % 6) + 1} of the cook.</p>
          </div>
        {/key}
      </div>
      <div class="mt-2 flex gap-2">
        <Button
          icon="arrow-left"
          onclick={() => {
            advanceDir = -1;
            advanceKey--;
          }}
        >
          back
        </Button>
        <Button
          iconAfter="arrow-right"
          onclick={() => {
            advanceDir = 1;
            advanceKey++;
          }}
          data-testid="fire-advance"
        >
          next
        </Button>
      </div>
    </Card>

    <Card>
      <div class="flex items-baseline justify-between gap-2">
        <span class="font-mono text-label text-primary uppercase">ring</span>
        <span class="qty text-[11px] text-faint">
          ochre under {motion.verbs.ring.warn_last_s} s
        </span>
      </div>
      <p class="mt-1 text-[12.5px] text-faint">{motion.verbs.ring.use}</p>
      <div class="mt-3 flex flex-wrap items-center gap-3">
        <Ring fraction={ringSeconds / 90} remaining={ringSeconds} done={ringSeconds === 0} size={84}>
          <span class="qty text-[15px]">{ringSeconds}s</span>
        </Ring>
        {#each [1, 0.75, 0.4] as f (f)}
          <Ring fraction={f} remaining={600} size={44} stroke={8} />
        {/each}
        <Ring fraction={0.12} remaining={11} size={44} stroke={8} />
        <Ring fraction={0} remaining={0} done size={44} stroke={8} />
      </div>
      <Button class="mt-2" onclick={runRing} data-testid="fire-ring">run it down</Button>
    </Card>

    <Card>
      <div class="flex items-baseline justify-between gap-2">
        <span class="font-mono text-label text-primary uppercase">slide</span>
        <span class="qty text-[11px] text-faint">{motion.verbs.slide.duration_ms} ms</span>
      </div>
      <p class="mt-1 text-[12.5px] text-faint">{motion.verbs.slide.use}</p>
      <div class="mt-3 flex gap-2">
        <Button
          onclick={() => {
            drawerSide = 'bottom';
            drawerOpen = true;
          }}
          data-testid="fire-slide"
        >
          sheet
        </Button>
        <Button
          onclick={() => {
            drawerSide = 'right';
            drawerOpen = true;
          }}
        >
          side
        </Button>
      </div>
    </Card>

    <Card>
      <div class="flex items-baseline justify-between gap-2">
        <span class="font-mono text-label text-primary uppercase">lift</span>
        <span class="qty text-[11px] text-faint">{motion.verbs.lift.duration_ms} ms</span>
      </div>
      <p class="mt-1 text-[12.5px] text-faint">{motion.verbs.lift.use}</p>
      <p class="mt-3 text-[12.5px] text-faint">
        Hover or press anything on this page — every pressable surface has it, guarded so a
        finger never leaves a stuck hover.
      </p>
      <Card lift tone="paper" size="sm" class="mt-2">a pressable surface</Card>
    </Card>
  </div>

  <!-- ─── components ───────────────────────────────────────────────────────── -->
  <h3 class={H}>Buttons</h3>
  <div class="mt-2 overflow-x-auto">
    <table class="w-full border-collapse text-left">
      <thead>
        <tr>
          <th class="pb-2 font-mono text-label text-faint uppercase">variant</th>
          {#each BUTTON_TONES as tone (tone)}
            <th class="pb-2 font-mono text-label text-faint uppercase">{tone}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each BUTTON_VARIANTS as variant (variant)}
          <tr>
            <td class="border-t border-line py-3 pr-4 font-mono text-[11px] text-ink-accent">{variant}</td>
            {#each BUTTON_TONES as tone (tone)}
              <td class="border-t border-line py-3 pr-4">
                <Button {variant} {tone} icon="check">label</Button>
              </td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
  <p class={SUB}>sizes, icon-only, loading, disabled, link</p>
  <div class="mt-2 flex flex-wrap items-center gap-2">
    <Button size="md">md · 44</Button>
    <Button size="lg">lg · 48</Button>
    <Button size="xl">xl · 56</Button>
    <Button icon="timer" aria-label="A timer" />
    <Button icon="timer" size="lg" aria-label="A timer, larger" />
    <Button loading>saving…</Button>
    <Button disabled>disabled</Button>
    <Button href="/admin" icon="arrow-left">a link</Button>
    <Button variant="primary" block class="mt-2">block</Button>
  </div>
  <p class={SUB}>on a --primary-deep fill</p>
  <div class="mt-2 flex flex-wrap items-center gap-2 rounded-card bg-primary-deep p-4">
    <span class="font-mono text-label text-off-white uppercase opacity-80">Scale</span>
    <Button variant="ghost" onFill icon="minus" aria-label="Fewer" />
    <span class="font-display text-[26px] text-off-white">6</span>
    <Button variant="ghost" onFill icon="plus" aria-label="More" />
    <Button variant="outline" onFill>base 6</Button>
  </div>

  <h3 class={H}>Chips</h3>
  <div class="mt-3 flex flex-wrap gap-2">
    <Chip selected={chipSelected} onclick={() => (chipSelected = !chipSelected)}>toggle me</Chip>
    <Chip>unselected</Chip>
    <Chip selected>selected</Chip>
    <Chip tone="quiet">quiet</Chip>
    <Chip tone="accent" selected>accent · a filter</Chip>
    <Chip icon="book" count={12}>with icon and count</Chip>
    <Chip size="sm">small</Chip>
    <Chip href="/admin/design" selected>a link, current</Chip>
    <Chip disabled>disabled</Chip>
  </div>

  <h3 class={H}>Cards</h3>
  <div class="mt-3 grid gap-3 sm:grid-cols-2">
    <Card>default — the glaze on the porcelain</Card>
    <Card lift>lift — a pressable card</Card>
    <Card tone="accent">accent — stale, or unreachable</Card>
    <Card tone="warning">warning — a GF flag, a form error</Card>
    <Card tone="paper">paper — a panel sunk into the page</Card>
    <Card href="/admin/design">a card that is a link (lifts by default)</Card>
    <Card size="sm">small padding</Card>
  </div>

  <h3 class={H}>Fields</h3>
  <div class="mt-3 grid gap-4 sm:grid-cols-2">
    <Field label="Title" hint="what a cook would call it">
      <Input bind:value={fieldValue} placeholder="Goulash" />
    </Field>
    <Field label="Web address" hint="permanent once saved" error={fieldError}>
      <Input mono placeholder="goulash" />
    </Field>
    <Field label="Unit">
      <Select
        bind:value={selectValue}
        options={[
          { value: '', label: '—' },
          { value: 'g', label: 'g' },
          { value: 'cup', label: 'cup' },
          { value: 'tbsp', label: 'tbsp' }
        ]}
      />
    </Field>
    <Field label="Notes" hint="**Lead-in:** supported">
      <Textarea rows={3} placeholder="a note" />
    </Field>
    <Field label="Flags" as="group">
      <div class="flex flex-wrap gap-4">
        <Checkbox bind:checked label="Gluten-free" />
        <Checkbox label="Doesn't scale" />
        <Checkbox checked disabled label="disabled" />
      </div>
    </Field>
    <div class="self-end">
      <Button onclick={() => (fieldError = fieldError ? null : 'That address is already taken.')}>
        {fieldError ? 'clear the error' : 'show an error'}
      </Button>
    </div>
  </div>

  <h3 class={H}>Skeletons</h3>
  <div class="mt-3 grid gap-3 sm:grid-cols-2">
    <Skeleton class="h-16" />
    <Skeleton lines={4} class="h-4" />
  </div>

  <h3 class={H}>Icons</h3>
  <p class="mt-2 text-[13px] text-faint">
    A 24 px grid, 1.75 px strokes, round caps and joins, in currentColor. {ICON_NAMES.length} of them.
  </p>
  <ul class="mt-3 grid list-none grid-cols-[repeat(auto-fill,minmax(5.5rem,1fr))] gap-2 p-0" data-testid="icons">
    {#each ICON_NAMES as name (name)}
      <li class="grid place-items-center gap-1 rounded-field border border-line bg-card p-2 text-ink-accent">
        <Icon {name} size={24} />
        <span class="qty text-[9.5px] text-faint">{name}</span>
      </li>
    {/each}
  </ul>

  <h3 class={H}>The tile</h3>
  <p class="mt-2 text-[13px] text-faint">
    A recipe without a photo wears <span class="qty">shared/design/tile.svg</span> in the one of
    four variants its slug picks — the same one on every device.
  </p>
  <div class="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4" data-testid="tiles">
    {#each TILE_VARIANTS as v, i (i)}
      {@const slug = ['mango-salsa', 'goulash', 'pancakes', 'souvlaki'][i]}
      <figure class="m-0">
        <div class="aspect-[3/2] overflow-hidden rounded-card border border-line">
          <Tile {slug} />
        </div>
        <figcaption class="qty mt-1 text-[10.5px] text-faint">
          {slug} · {v.rotate}° ×{v.scale}
        </figcaption>
      </figure>
    {/each}
  </div>
</section>

<Drawer bind:open={drawerOpen} side={drawerSide} title="A sheet">
  <p class="mt-2 text-body text-ink">
    It slides in on the <span class="qty">slide</span> verb behind the scrim, takes focus, keeps
    Tab inside, and closes on Escape or on the scrim.
  </p>
  <div class="mt-3 flex gap-2">
    <Button variant="primary">an action</Button>
    <Button variant="outline">another</Button>
  </div>
</Drawer>
