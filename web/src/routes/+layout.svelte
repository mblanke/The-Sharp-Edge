<script lang="ts">
  import '../app.css';
  import { onMount } from 'svelte';
  import { goto, onNavigate } from '$app/navigation';
  import { page } from '$app/state';
  import OfflineBanner from '$lib/components/OfflineBanner.svelte';
  import Toast from '$lib/components/Toast.svelte';
  import TimerTray from '$lib/components/TimerTray.svelte';
  import Icon from '$lib/components/ui/Icon.svelte';
  import { startTicker } from '$lib/timers';
  import { applyTheme, followSystemTheme, THEME_EVENT } from '$lib/prefs';

  let { children } = $props();

  // one ticker for every cook timer in the app; cook mode renders its own strip
  onMount(() => startTicker());
  const inCookMode = $derived(/\/cook$/.test(page.url.pathname));

  // ⌘K / Ctrl+K from any page: the home search box (home handles it locally)
  function onKey(e: KeyboardEvent) {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k' && page.url.pathname !== '/') {
      e.preventDefault();
      goto('/?focus=1');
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

  const pill = 'rounded-chip border border-line px-4 py-2 text-ink-accent no-underline';
  const navLinks = [
    { href: '/', label: 'Recipes', current: (p: string) => p === '/' },
    { href: '/library', label: 'Library', current: (p: string) => p.startsWith('/library') },
    { href: '/ask', label: 'Ask', current: (p: string) => p.startsWith('/ask') },
    { href: '/plan', label: 'Plan', current: (p: string) => p.startsWith('/plan') },
    { href: '/shopping', label: 'List', current: (p: string) => p.startsWith('/shopping') },
    { href: '/new', label: 'Add', current: (p: string) => p.startsWith('/new') }
  ];
</script>

<svelte:window onkeydown={onKey} />

<a
  href="#main"
  class="font-mono-label sr-only rounded-chip border border-line bg-card px-4 py-2 text-[11px] text-ink-accent uppercase tracking-widest focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[80]"
>
  skip to content
</a>
<div class="shell">
  <header id="top" class="border-b-2 border-ink py-6 text-center">
    <a href="/" class="inline-block">
      <img src="/logo.jpg" alt="The Sharp Edge — chef's recipe notebook" class="mx-auto w-40 rounded-xl" width="160" height="160" decoding="async" />
    </a>
    <h1 class="sr-only">The Sharp Edge</h1>
    <p class="mx-auto mt-2 max-w-[44ch] text-sm text-faint">
      Scan a card, land on its recipe, rescale the servings.
    </p>
    <nav class="font-mono-label mt-3 flex flex-wrap justify-center gap-2 text-[11px] uppercase tracking-widest">
      {#each navLinks as link (link.href)}
        <a href={link.href} aria-current={link.current(page.url.pathname) ? 'page' : undefined} class={pill}>{link.label}</a>
      {/each}
      <a
        href="/settings"
        aria-label="Settings"
        aria-current={page.url.pathname.startsWith('/settings') ? 'page' : undefined}
        class="inline-flex items-center rounded-chip border border-line px-3 py-2 text-faint no-underline"
      >
        <Icon name="gear" />
      </a>
      <button
        aria-label={dark ? 'Switch to daylight' : 'Switch to evening kitchen mode'}
        class="inline-flex items-center rounded-chip border border-line px-3 py-2 text-faint"
        onclick={toggleTheme}
      >
        <Icon name={dark ? 'sun' : 'moon'} />
      </button>
    </nav>
    <OfflineBanner />
  </header>

  <div id="main" class="column">
    {@render children()}
  </div>

  <footer class="mt-16 border-t-2 border-ink pt-4 text-[12.5px] text-faint">
    Quantities scale from each recipe's base yield · dashes mark to-taste amounts
    <br />
    <a href="#top" class="font-mono-label mt-2 inline-flex items-center gap-1 text-[11px] text-ink-accent uppercase tracking-widest">
      <Icon name="arrow-up" size={14} /> back to top
    </a>
  </footer>
</div>

{#if !inCookMode}
  <TimerTray />
{/if}
<Toast />
