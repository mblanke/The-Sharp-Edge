/** The six motion verbs of docs/design-language.md, read from shared/design/motion.json
 *  so the numbers here are the numbers in the spec — nothing else in the web app
 *  animates. Each verb honours `prefers-reduced-motion` through the `reduced` form in
 *  the JSON. The pure parts (easing, delays, the ring arithmetic) are unit-tested. */

import type { TransitionConfig } from 'svelte/transition';
import motion from '../../../shared/design/motion.json';

export const VERBS = motion.verbs;

// ---------------------------------------------------------------------------
// easing — CSS timing functions as JS, so a Svelte transition uses the same curve
// tokens.css does

/** A CSS `cubic-bezier(x1, y1, x2, y2)` as a function of progress. */
export function bezier(x1: number, y1: number, x2: number, y2: number): (t: number) => number {
  const ax = 3 * x1 - 3 * x2 + 1, bx = 3 * x2 - 6 * x1, cx = 3 * x1;
  const ay = 3 * y1 - 3 * y2 + 1, by = 3 * y2 - 6 * y1, cy = 3 * y1;
  const sampleX = (u: number) => ((ax * u + bx) * u + cx) * u;
  const sampleY = (u: number) => ((ay * u + by) * u + cy) * u;
  const slopeX = (u: number) => (3 * ax * u + 2 * bx) * u + cx;
  return (t: number) => {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    // Newton–Raphson on x(u) = t, then bisection if the slope is flat
    let u = t;
    for (let i = 0; i < 8; i++) {
      const dx = sampleX(u) - t;
      if (Math.abs(dx) < 1e-6) return sampleY(u);
      const d = slopeX(u);
      if (Math.abs(d) < 1e-6) break;
      u -= dx / d;
    }
    let lo = 0, hi = 1;
    u = t;
    while (hi - lo > 1e-6) {
      u = (lo + hi) / 2;
      if (sampleX(u) < t) lo = u;
      else hi = u;
    }
    return sampleY(u);
  };
}

const KEYWORDS: Record<string, [number, number, number, number]> = {
  linear: [0, 0, 1, 1],
  ease: [0.25, 0.1, 0.25, 1],
  'ease-in': [0.42, 0, 1, 1],
  'ease-out': [0, 0, 0.58, 1],
  'ease-in-out': [0.42, 0, 0.58, 1]
};

/** `ease-out`, `cubic-bezier(0.2, 0.8, 0.2, 1)`… → the curve. */
export function easingFn(css: string): (t: number) => number {
  const key = css.trim();
  if (key in KEYWORDS) return bezier(...KEYWORDS[key]);
  const m = /^cubic-bezier\(\s*([\d.-]+)\s*,\s*([\d.-]+)\s*,\s*([\d.-]+)\s*,\s*([\d.-]+)\s*\)$/.exec(key);
  if (!m) throw new Error(`unknown easing: ${css}`);
  return bezier(Number(m[1]), Number(m[2]), Number(m[3]), Number(m[4]));
}

/** True when the OS asks for less motion. Safe on the server. */
export function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

// ---------------------------------------------------------------------------
// settle — a page, sheet or card's content arriving: fade from 0 and a 6 px rise

export function settle(
  _node: Element,
  { delay = 0, reduced = prefersReducedMotion() }: { delay?: number; reduced?: boolean } = {}
): TransitionConfig {
  const v = VERBS.settle;
  const duration = reduced ? v.reduced.duration_ms : v.duration_ms;
  const distance = reduced ? v.reduced.distance_px : v.distance_px;
  return {
    delay,
    duration,
    easing: easingFn(v.easing),
    css: (t, u) => `opacity: ${v.opacity_from + t * (1 - v.opacity_from)}; transform: translateY(${u * distance}px)`
  };
}

// ---------------------------------------------------------------------------
// ripple — quantities after a yield change: an ochre flash sweeps the list top to
// bottom. The colour itself is CSS (`.qty.flash`, tokens.css); this is the stagger.

/** Per-row delay in ms, top to bottom. Reduced motion keeps the flash and drops the sweep. */
export function rippleDelays(count: number, reduced = prefersReducedMotion()): number[] {
  const stagger = reduced ? VERBS.ripple.reduced.stagger_ms : VERBS.ripple.stagger_ms;
  return Array.from({ length: Math.max(0, count) }, (_, i) => i * stagger);
}

/** How long the flash class stays on so the last row has had its full flash. */
export function rippleHold(count: number, reduced = prefersReducedMotion()): number {
  const delays = rippleDelays(count, reduced);
  return VERBS.ripple.duration_ms + (delays[delays.length - 1] ?? 0);
}

// ---------------------------------------------------------------------------
// advance — next or previous step in cook mode: crossfade with a 24 px slide in the
// swipe direction. The outgoing step leaves the way the incoming one arrives.

export function advance(
  _node: Element,
  { direction = 1, reduced = prefersReducedMotion() }: { direction?: 1 | -1; reduced?: boolean } = {},
  options: { direction: 'in' | 'out' | 'both' } = { direction: 'both' }
): TransitionConfig {
  const v = VERBS.advance;
  const duration = reduced ? v.reduced.duration_ms : v.duration_ms;
  const distance = reduced ? v.reduced.distance_px : v.distance_px;
  const sign = options.direction === 'out' ? -direction : direction;
  return {
    duration,
    easing: easingFn(v.easing),
    css: (t, u) => `opacity: ${t}; transform: translateX(${sign * u * distance}px)`
  };
}

// ---------------------------------------------------------------------------
// ring — a running timer's arc drains on the wall clock; ochre in the last 60 s;
// one pulse when done. The arc is an SVG circle with pathLength=100.

export const RING = {
  /** the arc's pathLength, so dasharray is in percent */
  pathLength: 100,
  warnLastS: VERBS.ring.warn_last_s,
  pulseMs: VERBS.ring.duration_ms,
  pulses: VERBS.ring.pulses
} as const;

/** `stroke-dasharray` for an arc showing `fraction` (1 = full circle, 0 = gone). */
export function arcDasharray(fraction: number, pathLength: number = RING.pathLength): string {
  const f = Number.isFinite(fraction) ? Math.min(1, Math.max(0, fraction)) : 0;
  return `${Math.round(f * pathLength * 1000) / 1000} ${pathLength}`;
}

/** The last-60-seconds rule: ochre while time is short but not yet up. */
export function ringWarning(remainingSeconds: number): boolean {
  return remainingSeconds > 0 && remainingSeconds <= RING.warnLastS;
}

/** The colour token the arc wears. `done` is also ochre (and pulses once). */
export function ringTone(remainingSeconds: number, done = false): 'accent' | 'ink-accent' {
  return done || ringWarning(remainingSeconds) ? 'accent' : 'ink-accent';
}

// ---------------------------------------------------------------------------
// slide — a sheet or drawer opening and closing, behind the scrim

export function slide(
  _node: Element,
  { axis = 'y', reduced = prefersReducedMotion() }: { axis?: 'x' | 'y'; reduced?: boolean } = {}
): TransitionConfig {
  const v = VERBS.slide;
  const duration = reduced ? v.reduced.duration_ms : v.duration_ms;
  return {
    duration,
    easing: easingFn(v.easing),
    css: (_t, u) => (axis === 'y' ? `transform: translateY(${u * 100}%)` : `transform: translateX(${u * 100}%)`)
  };
}

/** The scrim fades on the same clock as the sheet it sits behind. */
export function scrim(_node: Element, { reduced = prefersReducedMotion() }: { reduced?: boolean } = {}): TransitionConfig {
  const v = VERBS.slide;
  return { duration: reduced ? v.reduced.duration_ms : v.duration_ms, css: (t) => `opacity: ${t}` };
}

// ---------------------------------------------------------------------------
// lift — press or hover on any pressable surface. The verb is CSS (`.lift` in
// tokens.css, guarded by `@media (hover: hover)`); this is the class a component adds.

export const LIFT = VERBS.lift;

export function liftClass(enabled = true): string {
  return enabled ? 'lift' : '';
}
