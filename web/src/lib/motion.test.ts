import { describe, expect, it } from 'vitest';
import motion from '../../../shared/design/motion.json';
import {
  advance,
  arcDasharray,
  bezier,
  easingFn,
  liftClass,
  RING,
  ringTone,
  ringWarning,
  rippleDelays,
  rippleHold,
  scrim,
  settle,
  slide,
  VERBS
} from './motion';

const node = {} as Element;

describe('easing', () => {
  it('cubic-bezier hits both ends and stays monotonic on the spec curves', () => {
    for (const css of ['ease', 'ease-out', 'ease-in-out', 'linear', VERBS.slide.easing]) {
      const f = easingFn(css);
      expect(f(0)).toBe(0);
      expect(f(1)).toBe(1);
      let last = 0;
      for (let t = 0.05; t <= 1; t += 0.05) {
        const y = f(t);
        expect(y).toBeGreaterThanOrEqual(last - 1e-9);
        last = y;
      }
    }
  });

  it('linear is the identity and ease-out front-loads', () => {
    expect(bezier(0, 0, 1, 1)(0.3)).toBeCloseTo(0.3, 4);
    expect(easingFn('ease-out')(0.5)).toBeGreaterThan(0.5);
    expect(easingFn('ease-in')(0.5)).toBeLessThan(0.5);
  });

  it('refuses an easing the spec does not name', () => {
    expect(() => easingFn('bounce')).toThrow();
  });
});

describe('settle', () => {
  it('is 160 ms ease-out from opacity 0 with a 6 px rise', () => {
    const c = settle(node, { reduced: false });
    expect(c.duration).toBe(motion.verbs.settle.duration_ms);
    expect(c.css?.(0, 1)).toBe('opacity: 0; transform: translateY(6px)');
    expect(c.css?.(1, 0)).toBe('opacity: 1; transform: translateY(0px)');
  });
  it('appears in place under reduced motion', () => {
    const c = settle(node, { reduced: true });
    expect(c.duration).toBe(0);
    expect(c.css?.(0, 1)).toContain('translateY(0px)');
  });
});

describe('ripple', () => {
  it('staggers 20 ms per row, top to bottom', () => {
    expect(rippleDelays(4, false)).toEqual([0, 20, 40, 60]);
    expect(rippleHold(4, false)).toBe(450 + 60);
  });
  it('keeps the flash but drops the sweep under reduced motion', () => {
    expect(rippleDelays(4, true)).toEqual([0, 0, 0, 0]);
    expect(rippleHold(4, true)).toBe(motion.verbs.ripple.reduced.duration_ms);
  });
  it('copes with an empty list', () => {
    expect(rippleDelays(0)).toEqual([]);
    expect(rippleHold(0, false)).toBe(450);
  });
});

describe('advance', () => {
  it('slides in from the swipe direction and out the other way', () => {
    const inward = advance(node, { direction: 1, reduced: false }, { direction: 'in' });
    const outward = advance(node, { direction: 1, reduced: false }, { direction: 'out' });
    expect(inward.duration).toBe(220);
    expect(inward.css?.(0, 1)).toBe('opacity: 0; transform: translateX(24px)');
    expect(outward.css?.(0, 1)).toBe('opacity: 0; transform: translateX(-24px)');
  });
  it('going back mirrors the slide', () => {
    const c = advance(node, { direction: -1, reduced: false }, { direction: 'in' });
    expect(c.css?.(0, 1)).toContain('translateX(-24px)');
  });
  it('is a 120 ms crossfade under reduced motion', () => {
    const c = advance(node, { direction: 1, reduced: true }, { direction: 'in' });
    expect(c.duration).toBe(120);
    expect(c.css?.(0, 1)).toBe('opacity: 0; transform: translateX(0px)');
  });
});

describe('ring', () => {
  it('draws the remaining fraction of a pathLength-100 arc', () => {
    expect(arcDasharray(1)).toBe('100 100');
    expect(arcDasharray(0.25)).toBe('25 100');
    expect(arcDasharray(0)).toBe('0 100');
  });
  it('clamps nonsense', () => {
    expect(arcDasharray(1.7)).toBe('100 100');
    expect(arcDasharray(-3)).toBe('0 100');
    expect(arcDasharray(NaN)).toBe('0 100');
  });
  it('turns ochre for the last 60 seconds, and on done', () => {
    expect(RING.warnLastS).toBe(60);
    expect(ringWarning(61)).toBe(false);
    expect(ringWarning(60)).toBe(true);
    expect(ringWarning(1)).toBe(true);
    expect(ringWarning(0)).toBe(false); // done is its own state
    expect(ringTone(600)).toBe('ink-accent');
    expect(ringTone(30)).toBe('accent');
    expect(ringTone(0, true)).toBe('accent');
  });
  it('pulses once, for 600 ms', () => {
    expect(RING.pulseMs).toBe(motion.verbs.ring.duration_ms);
    expect(RING.pulses).toBe(1);
  });
});

describe('slide', () => {
  it('is 260 ms on the sheet curve, from fully off-screen', () => {
    const c = slide(node, { reduced: false });
    expect(c.duration).toBe(260);
    expect(c.css?.(0, 1)).toBe('transform: translateY(100%)');
    expect(slide(node, { axis: 'x', reduced: false }).css?.(0, 1)).toBe('transform: translateX(100%)');
  });
  it('appears in place under reduced motion, scrim included', () => {
    expect(slide(node, { reduced: true }).duration).toBe(0);
    expect(scrim(node, { reduced: true }).duration).toBe(0);
    expect(scrim(node, { reduced: false }).duration).toBe(260);
  });
});

describe('lift', () => {
  it('is the class tokens.css implements', () => {
    expect(liftClass()).toBe('lift');
    expect(liftClass(false)).toBe('');
  });
});
