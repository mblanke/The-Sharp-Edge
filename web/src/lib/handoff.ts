/** Handoff: the scale factor, the step and the running timers travel with a recipe.
 *
 *  The contract is a URL query so it works everywhere: iPad → phone through Handoff
 *  (`webpageURL`), web → web by pasting a link, web → the native app through the
 *  `sharpedge://` scheme (the tailnet is plain HTTP, so browser Handoff cannot be
 *  used). The iOS `HandoffPayload` builds and parses exactly this shape:
 *
 *      /r/<slug>?yield=6
 *      /r/<slug>/cook?yield=6&step=3&t=3:1726600000:900,5:p540:1200
 *
 *  `t` lists timers as `step:endAt:total` (epoch seconds, running) or
 *  `step:p<left>:total` (seconds left, paused). `total` is the step's full length and
 *  is optional when reading: a third field was added after the first two, and a parser
 *  that ignores it still opens the recipe.
 *
 *  It is not decoration. Without it the receiving device has to infer the length from
 *  what is left, which for a paused timer makes `total === left` — and `isIdle` reads
 *  that as "never started", so the timer is adopted correctly and then hidden from the
 *  tray. `handoff.ts` rounds `left` to whole seconds, which guaranteed the collision.
 *  Pure; the pages read and write it. */

export interface HandoffTimer {
  /** 0-based step index. */
  step: number;
  /** ms timestamp while running, null while paused. */
  endAt: number | null;
  /** seconds left while paused (0 while running). */
  left: number;
  /** The step's full length in seconds, for the ring to drain against. */
  total?: number;
}

export interface Handoff {
  yield?: number;
  step?: number;
  timers: HandoffTimer[];
}

function positiveInt(v: string | null): number | undefined {
  if (v === null || v === '') return undefined;
  const n = Number(v);
  return Number.isInteger(n) && n >= 0 ? n : undefined;
}

export function parseHandoff(search: string | URLSearchParams): Handoff {
  const q = typeof search === 'string' ? new URLSearchParams(search.replace(/^\?/, '')) : search;
  const y = positiveInt(q.get('yield'));
  const step = positiveInt(q.get('step'));
  const timers: HandoffTimer[] = [];
  const t = q.get('t');
  if (t) {
    for (const item of t.split(',')) {
      const [s, v, rawTotal] = item.split(':');
      const stepIndex = positiveInt(s ?? null);
      if (stepIndex === undefined || !v) continue;
      // Absent on a link built before `total` joined the shape; a bad one is dropped on
      // its own rather than losing the timer.
      const parsed = rawTotal === undefined ? NaN : Number(rawTotal);
      const total = Number.isFinite(parsed) && parsed > 0 ? parsed : undefined;
      if (v.startsWith('p')) {
        const left = Number(v.slice(1));
        if (Number.isFinite(left) && left >= 0) timers.push({ step: stepIndex, endAt: null, left, total });
      } else {
        const end = Number(v);
        if (Number.isFinite(end) && end > 0) timers.push({ step: stepIndex, endAt: end * 1000, left: 0, total });
      }
    }
  }
  const out: Handoff = { timers };
  if (y !== undefined && y >= 1) out.yield = y;
  if (step !== undefined) out.step = step;
  return out;
}

export function buildHandoffQuery(h: Handoff): string {
  const q = new URLSearchParams();
  if (h.yield !== undefined) q.set('yield', String(h.yield));
  if (h.step !== undefined) q.set('step', String(h.step));
  if (h.timers.length) {
    q.set(
      't',
      h.timers
        .map((t) => {
          const head = t.endAt === null ? `p${Math.round(t.left)}` : String(Math.round(t.endAt / 1000));
          const tail = t.total === undefined ? '' : `:${Math.round(t.total)}`;
          return `${t.step}:${head}${tail}`;
        })
        .join(',')
    );
  }
  return q.toString();
}

/** The web path for a recipe or its cook mode carrying the handoff. */
export function handoffPath(slug: string, h: Handoff, cook: boolean): string {
  const q = buildHandoffQuery(h);
  const base = cook ? `/r/${slug}/cook` : `/r/${slug}`;
  return q ? `${base}?${q}` : base;
}

/** The native-app link with the same query; the iOS `Route` parser accepts it. */
export function appLink(slug: string, h: Handoff, cook: boolean): string {
  const q = buildHandoffQuery(h);
  const base = cook ? `sharpedge://cook/${slug}` : `sharpedge://r/${slug}`;
  return q ? `${base}?${q}` : base;
}
