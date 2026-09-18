import { describe, expect, it } from 'vitest';
import { ICON_GRID, ICON_NAMES, ICONS, type IconName } from './icons';

/** Every Svelte source under src/, as text — Vite resolves the glob at transform time. */
const SOURCES = import.meta.glob('../**/*.svelte', { query: '?raw', import: 'default', eager: true }) as Record<
  string,
  string
>;

/** The glyphs docs/design-language.md and the component layer count on. */
const REQUIRED: IconName[] = [
  'book', 'cart', 'calendar', 'timer', 'check', 'x', 'arrow-left', 'arrow-right', 'arrow-up',
  'search', 'chat', 'print', 'camera', 'mic', 'speaker', 'gear', 'sun', 'moon', 'leaf', 'basket',
  'sparkles', 'plus', 'minus', 'edit', 'share', 'play', 'pause', 'list', 'external'
];

/** Every icon name a `<Icon …>` in the sources asks for: `name="x"` literally, or
 *  the string literals inside `name={cond ? 'a' : 'b'}`. */
function usedIconNames(): Map<string, string[]> {
  const uses = new Map<string, string[]>();
  for (const [file, text] of Object.entries(SOURCES)) {
    for (const m of text.matchAll(/<Icon\b[^>]*?\bname=(?:"([^"]+)"|\{([^}]*)\})/g)) {
      const names = m[1] ? [m[1]] : [...m[2].matchAll(/'([\w-]+)'/g)].map((q) => q[1]);
      for (const n of names) uses.set(n, [...(uses.get(n) ?? []), file]);
    }
  }
  return uses;
}

describe('the icon set', () => {
  it('has every required glyph', () => {
    for (const name of REQUIRED) expect(ICONS, name).toHaveProperty(name);
  });

  it('draws every name as path data on the 24 grid', () => {
    for (const name of ICON_NAMES) {
      const d = ICONS[name];
      expect(d, name).toMatch(/^M/);
      // only path commands, numbers and separators — no fill, no transforms, no ids
      expect(d, name).toMatch(/^[MLHVCSQTAZmlhvcsqtaz0-9 .,-]+$/);
      // nothing leaves the grid; relative moves are bounded by the same edge
      for (const tok of d.match(/-?\d*\.?\d+/g) ?? []) {
        expect(Math.abs(Number(tok)), `${name}: ${tok}`).toBeLessThanOrEqual(ICON_GRID);
      }
    }
  });

  it('is what every <Icon name> in the sources asks for', () => {
    const uses = usedIconNames();
    expect(Object.keys(SOURCES).length).toBeGreaterThan(10); // the glob really found the routes
    expect(uses.size).toBeGreaterThan(10); // and they really use icons
    for (const [name, where] of uses) {
      expect(ICON_NAMES, `${name} used in ${where.join(', ')}`).toContain(name);
    }
  });
});
