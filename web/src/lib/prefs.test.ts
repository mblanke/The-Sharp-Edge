import { describe, expect, it } from 'vitest';
import html from '../app.html?raw';
import { resolveTheme } from './prefs';

// The table the pre-paint script in app.html and applyTheme() must both follow.
describe('resolveTheme', () => {
  const table: [string | null, boolean, 'light' | 'dark'][] = [
    ['dark', false, 'dark'],
    ['dark', true, 'dark'],
    ['light', true, 'light'],
    ['light', false, 'light'],
    [null, true, 'dark'],
    [null, false, 'light'],
    ['', true, 'dark'],
    ['system', true, 'dark'],
    ['garbage', false, 'light']
  ];
  for (const [stored, osDark, want] of table) {
    it(`stored=${JSON.stringify(stored)} osDark=${osDark} → ${want}`, () => {
      expect(resolveTheme(stored, osDark)).toBe(want);
    });
  }
});

// The inline script runs before the bundle exists, so it cannot import resolveTheme.
// Pin the two together: it must read the same key and honour the OS, not just 'dark'.
describe('app.html pre-paint script', () => {
  const script = html.slice(html.indexOf('<script>'), html.indexOf('</script>'));

  it('reads the shared preference key', () => {
    expect(script).toContain("localStorage.getItem('sharp-edge-theme')");
  });
  it('falls back to the OS scheme', () => {
    expect(script).toContain('prefers-color-scheme: dark');
    expect(script).toContain("t !== 'light'");
  });
  it('paints dark through data-theme like applyTheme does', () => {
    expect(script).toContain("document.documentElement.dataset.theme = 'dark'");
  });
});
