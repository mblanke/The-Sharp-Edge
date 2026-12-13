<script lang="ts">
  import '../app.css';
  import { onMount } from 'svelte';
  import { goto, onNavigate } from '$app/navigation';
  import { page } from '$app/state';
  import OfflineBanner from '$lib/components/OfflineBanner.svelte';
  import Toast from '$lib/components/Toast.svelte';
  import TimerTray from '$lib/components/TimerTray.svelte';
  import ShortcutsSheet from '$lib/components/ShortcutsSheet.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import Chip from '$lib/components/ui/Chip.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import { startTicker } from '$lib/timers';
  import { applyTheme, followSystemTheme, THEME_EVENT } from '$lib/prefs';

  let { children } = $props();

  // one ticker for every cook timer in the app; cook mode renders its own strip
  onMount(() => startTicker());
  const inCookMode = $derived(/\/cook$/.test(page.url.pathname));

  // Keyboard, for the iPad with a Magic Keyboard (docs/design-language.md):
  // ⌘K finds a recipe from anywhere (home handles it locally), ⌘N starts a new one.
  // Cook mode owns the rest — ← → space, T, I, Esc — while it is on screen.
  // `?` and `g` + letter live in ShortcutsSheet.
  function onKey(e: KeyboardEvent) {
    if (!(e.metaKey || e.ctrlKey)) return;
    const key = e.key.toLowerCase();
    if (key === 'k' && page.url.pathname !== '/') {
      e.preventDefault();
      goto('/?focus=1');
    } else if (key === 'n' && !e.shiftKey && !page.url.pathname.startsWith('/new')) {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      e.preventDefault();
      goto('/new');
    }
  }

  // gentle page crossfade where supported (reduced-motion handled in CSS)
  onNavigate((navigation) => {
    if (!document.startViewTransition) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    return new Promise((resolve) => {
      document.startViewTransition(async () => {
        resolve();
        await navigation.complete;
      });
    });
  });

  // evening kitchen mode — a stored choice wins, otherwise the OS (and we follow
  // the OS live while nothing is stored). The pre-paint script in app.html has
  // already painted; this only keeps the toggle honest and tracks later changes.
  let dark = $state(false);
  onMount(() => {
    const sync = () => (dark = document.documentElement.dataset.theme === 'dark');
    sync();
    document.addEventListener(THEME_EVENT, sync);
    const stop = followSystemTheme();
    return () => {
      document.removeEventListener(THEME_EVENT, sync);
      stop();
    };
  });
  function toggleTheme() {
    applyTheme(dark ? 'light' : 'dark');
  }

  const navLinks = [
    { href: '/', label: 'Recipes', current: (p: string) => p === '/' },
    { href: '/library', label: 'Library', current: (p: string) => p.startsWith('/library') },
    { href: '/ask', label: 'Ask', current: (p: string) => p.startsWith('/ask') },
    { href: '/plan', label: 'Plan', current: (p: string) => p.startsWith('/plan') },
    { href: '/shopping', label: 'List', current: (p: string) => p.startsWith('/shopping') },
    // Who is eating and what the kitchen owns: the two inputs every constraint and
    // shared-gear check depends on, and until now no screen could set either.
    { href: '/table', label: 'Table', current: (p: string) => p.startsWith('/table') },
    { href: '/kitchen', label: 'Kitchen', current: (p: string) => p.startsWith('/kitchen') },
    { href: '/new', label: 'Add', current: (p: string) => p.startsWith('/new') }
  ];
</script>

<svelte:window onkeydown={onKey} />

<a
  href="#main"
  class="sr-only rounded-chip border border-line bg-card px-4 py-2 font-mono text-label text-ink-accent uppercase focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[80]"
>
  skip to content
</a>
<div class="shell">
  <header id="top" class="border-b-2 border-ink pt-[max(20px,env(safe-area-inset-top))] pb-4">
    <div class="flex items-center gap-3">
      <a href="/" class="shrink-0" aria-label="The Sharp Edge — home">
        <img src="/logo.svg" alt="" class="h-12 w-12 rounded-[10px]" width="48" height="48" decoding="async" />
      </a>
      <div class="min-w-0 flex-1">
        <h1 class="font-display text-title leading-tight text-ink">
          <a href="/" class="text-ink no-underline">The Sharp Edge</a>
        </h1>
        <p class="truncate text-[12.5px] text-faint">Scan a card, land on its recipe, rescale the servings.</p>
      </div>
      <span class="flex shrink-0 gap-2">
        <Chip href="/settings" icon="gear" aria-label="Settings" selected={page.url.pathname.startsWith('/settings')} />
        <Button
          variant="outline"
          tone="quiet"
          icon={dark ? 'sun' : 'moon'}
          aria-label={dark ? 'Switch to daylight' : 'Switch to evening kitchen mode'}
          onclick={toggleTheme}
        />
      </span>
    </div>
    <nav class="mt-4 flex flex-wrap gap-2" aria-label="Main">
      {#each navLinks as link (link.href)}
        <Chip href={link.href} selected={link.current(page.url.pathname)}>{link.label}</Chip>
      {/each}
    </nav>
    <OfflineBanner />
  </header>

  <div id="main" class="column">
    {@render children()}
  </div>

  <footer class="mt-16 border-t-2 border-ink pt-4 text-[12.5px] text-faint">
    Quantities scale from each recipe's base yield · dashes mark to-taste amounts
    <br />
    <a href="#top" class="mt-2 inline-flex items-center gap-1 font-mono text-label text-ink-accent uppercase">
      <Icon name="arrow-up" size={14} /> back to top
    </a>
  </footer>
</div>

{#if !inCookMode}
  <TimerTray />
{/if}
<Toast />
<ShortcutsSheet {inCookMode} />
