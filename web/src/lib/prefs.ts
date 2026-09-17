/** Per-device preferences, all in localStorage under one prefix. The recipe, cook
 *  and settings pages read the same keys; nothing here reaches the server. */

import type { UnitSystem } from './scaling';

export const KEYS = {
  theme: 'sharp-edge-theme',
  units: 'sharp-edge-units',
  cookText: 'sharp-edge-cook-text',
  cookHint: 'sharp-edge-cook-hint',
  recent: 'sharp-edge-recent',
  timers: 'sharp-edge-timers'
} as const;

export function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function write(key: string, value: string | null): void {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // private mode — the preference lasts for this page only
  }
}

export type Theme = 'light' | 'dark' | 'system';

export function readTheme(): Theme {
  const v = read(KEYS.theme);
  return v === 'light' || v === 'dark' ? v : 'system';
}

/** The scheme to paint: a stored choice wins, otherwise the OS. Pure, so the
 *  pre-paint script in app.html and the running app can be held to one table. */
export function resolveTheme(stored: string | null, osDark: boolean): 'light' | 'dark' {
  if (stored === 'dark') return 'dark';
  if (stored === 'light') return 'light';
  return osDark ? 'dark' : 'light';
}

/** Fired on `document` whenever the painted scheme changes, so the header toggle
 *  and the Settings page agree without sharing state. */
export const THEME_EVENT = 'sharp-edge:theme';

const DARK_QUERY = '(prefers-color-scheme: dark)';

function paint(scheme: 'light' | 'dark'): void {
  document.documentElement.dataset.theme = scheme === 'dark' ? 'dark' : '';
  document.dispatchEvent(new Event(THEME_EVENT));
}

/** Applies and persists. `system` clears the stored choice and follows the OS. */
export function applyTheme(theme: Theme): void {
  write(KEYS.theme, theme === 'system' ? null : theme);
  paint(resolveTheme(theme === 'system' ? null : theme, window.matchMedia(DARK_QUERY).matches));
}

/** While the preference is `system`, repaint when the OS flips (sunset on an iPad
 *  on the counter). Returns the unsubscribe. */
export function followSystemTheme(): () => void {
  const mq = window.matchMedia(DARK_QUERY);
  const sync = () => {
    if (readTheme() === 'system') paint(resolveTheme(null, mq.matches));
  };
  mq.addEventListener('change', sync);
  return () => mq.removeEventListener('change', sync);
}

export function readUnits(): UnitSystem {
  const v = read(KEYS.units);
  return v === 'metric' || v === 'imperial' ? v : 'recipe';
}

export interface RecentRecipe {
  slug: string;
  title: string;
  at: number;
}

export function readRecent(): RecentRecipe[] {
  try {
    const list = JSON.parse(read(KEYS.recent) ?? '[]');
    return Array.isArray(list) ? list.filter((r) => r && typeof r.slug === 'string') : [];
  } catch {
    return [];
  }
}

/** Most recent first, one entry per slug, capped. */
export function recordRecent(slug: string, title: string, limit = 8): void {
  const rest = readRecent().filter((r) => r.slug !== slug);
  write(KEYS.recent, JSON.stringify([{ slug, title, at: Date.now() }, ...rest].slice(0, limit)));
}

/** Every per-recipe key this device keeps: ticks and cook positions. */
export function forgetRecipeState(): number {
  let n = 0;
  try {
    const doomed: string[] = [];
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (k && (k.startsWith('sharp-edge-checked-') || k.startsWith('sharp-edge-cookpos-'))) doomed.push(k);
    }
    for (const k of doomed) {
      localStorage.removeItem(k);
      n++;
    }
  } catch {
    // storage blocked
  }
  return n;
}
