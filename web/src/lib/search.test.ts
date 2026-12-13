import { describe, expect, it } from 'vitest';
import { twoStage } from './search';

type Shown = { chunks: string[]; final: boolean };

/** A fetch whose fast and full answers resolve when the test says so. */
function controlled() {
  const pending: Record<'fast' | 'full', (r: Response) => void> = { fast: () => {}, full: () => {} };
  const fetcher = (url: string) =>
    new Promise<Response>((resolve) => {
      pending[url.includes('fast=true') ? 'fast' : 'full'] = resolve;
    });
  const answer = (stage: 'fast' | 'full', body: unknown, status = 200) =>
    pending[stage](new Response(JSON.stringify(body), { status }));
  return { fetcher: fetcher as typeof fetch, answer };
}

const tick = () => new Promise((r) => setTimeout(r, 0));

describe('twoStage (docs/next-version.md, slice 3)', () => {
  it('shows the fast result first, then replaces it with the full one', async () => {
    const { fetcher, answer } = controlled();
    const shown: Shown[] = [];
    const done = twoStage<string>('/api/search?q=x', (chunks, final) => shown.push({ chunks, final }), fetcher);
    answer('fast', ['quick']);
    await tick();
    answer('full', ['best']);
    await done;
    expect(shown).toEqual([
      { chunks: ['quick'], final: false },
      { chunks: ['best'], final: true }
    ]);
  });

  it('never lets a late fast result overwrite the full one', async () => {
    const { fetcher, answer } = controlled();
    const shown: Shown[] = [];
    const done = twoStage<string>('/api/search?q=x', (chunks, final) => shown.push({ chunks, final }), fetcher);
    answer('full', ['best']);
    await done;
    answer('fast', ['quick']);
    await tick();
    expect(shown).toEqual([{ chunks: ['best'], final: true }]);
  });

  it('a failed fast stage is silent; a failed full stage throws', async () => {
    const { fetcher, answer } = controlled();
    const shown: Shown[] = [];
    const done = twoStage<string>('/api/search?q=x', (chunks, final) => shown.push({ chunks, final }), fetcher);
    answer('fast', {}, 502);
    await tick();
    answer('full', {}, 502);
    await expect(done).rejects.toThrow('search failed (502)');
    expect(shown).toEqual([]);
  });
});
