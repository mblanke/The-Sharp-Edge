import { describe, expect, it } from 'vitest';
import { appLink, buildHandoffQuery, handoffPath, parseHandoff } from './handoff';

describe('handoff query', () => {
  it('round-trips yield, step and timers', () => {
    const h = { yield: 6, step: 3, timers: [{ step: 3, endAt: 1726600000000, left: 0 }, { step: 5, endAt: null, left: 540 }] };
    const q = buildHandoffQuery(h);
    expect(q).toBe('yield=6&step=3&t=3%3A1726600000%2C5%3Ap540');
    expect(parseHandoff(q)).toEqual(h);
    expect(parseHandoff(`?${q}`)).toEqual(h);
  });

  it('is lenient with junk', () => {
    expect(parseHandoff('yield=-2&step=x&t=a:b,3:,4:p-1,:12,5:0')).toEqual({ timers: [] });
    expect(parseHandoff('')).toEqual({ timers: [] });
    expect(parseHandoff('yield=0')).toEqual({ timers: [] });
  });

  it('builds web and app links', () => {
    expect(handoffPath('goulash', { timers: [] }, false)).toBe('/r/goulash');
    expect(handoffPath('goulash', { yield: 8, step: 2, timers: [] }, true)).toBe('/r/goulash/cook?yield=8&step=2');
    expect(appLink('goulash', { yield: 8, timers: [] }, false)).toBe('sharpedge://r/goulash?yield=8');
    expect(appLink('goulash', { step: 1, timers: [{ step: 1, endAt: null, left: 90 }] }, true)).toBe(
      'sharpedge://cook/goulash?step=1&t=1%3Ap90'
    );
  });
});
