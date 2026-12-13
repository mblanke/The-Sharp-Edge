import { describe, expect, it } from 'vitest';
import { handle } from './hooks.server';

const run = (response: Response) =>
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  handle({ event: {} as any, resolve: async () => response });

describe('Server-Timing (docs/next-version.md, slice 2)', () => {
  it('adds the render time', async () => {
    const res = await run(new Response('ok'));
    expect(res.headers.get('server-timing')).toMatch(/^ssr;dur=\d+(\.\d+)?$/);
  });

  it('keeps a timing that is already there', async () => {
    const res = await run(new Response('ok', { headers: { 'server-timing': 'app;dur=4.0' } }));
    expect(res.headers.get('server-timing')).toMatch(/^app;dur=4\.0, ssr;dur=/);
  });

  it('never breaks a response whose headers are immutable', async () => {
    const immutable = Response.redirect('http://x.test/', 302);
    const res = await run(immutable);
    expect(res.status).toBe(302);
  });
});
