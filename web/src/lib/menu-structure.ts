/** The shape of a multi-course menu before any dish is chosen.
 *
 *  A literal port of `api/app/services/menu_structure.py`, pinned case-for-case by
 *  `shared/fixtures/menu_structure.*.json` (CLAUDE.md §14). The course vocabulary is
 *  in classical service order; `defaultStructure(n)` proposes a service for a course
 *  count, `quantify` rebuilds the ordered slots from per-type counts, and `validate`
 *  reports issues so a screen can point at the stepper that caused them. Portions are
 *  part of the structure: an amuse-bouche is one bite whatever the menu. */

export const MAX_COURSES = 16;

/** Course types in service order. The position *is* the order rule. */
export const COURSE_TYPES = [
  'amuse',
  'appetizer',
  'soup',
  'salad',
  'fish',
  'intermezzo',
  'main',
  'cheese',
  'dessert',
  'mignardises'
] as const;

export type CourseType = (typeof COURSE_TYPES)[number];

export const COURSE_LABELS: Record<CourseType, string> = {
  amuse: 'Amuse-bouche',
  appetizer: 'Appetizer',
  soup: 'Soup',
  salad: 'Salad',
  fish: 'Fish',
  intermezzo: 'Intermezzo',
  main: 'Main',
  cheese: 'Cheese',
  dessert: 'Dessert',
  mignardises: 'Mignardises'
};

export const PORTION_FACTORS: Record<string, number> = {
  bite: 0.15,
  cup: 0.5,
  small: 0.5,
  half: 0.6,
  full: 1.0
};

export interface Slot {
  type: string;
  portion: string;
  label?: string;
}

export interface Issue {
  code: string;
  severity: 'error' | 'warning';
  message: string;
  index?: number;
}

const RANK = new Map<string, number>(COURSE_TYPES.map((t, i) => [t, i]));

export function isCourseType(t: string): t is CourseType {
  return RANK.has(t);
}

export function portionFor(type: string, n: number): string {
  if (type === 'amuse' || type === 'intermezzo' || type === 'mignardises') return 'bite';
  if (type === 'soup') return n >= 5 ? 'cup' : 'full';
  if (type === 'appetizer' || type === 'salad' || type === 'fish' || type === 'cheese')
    return n >= 5 ? 'small' : 'full';
  if (type === 'main') return n >= 7 ? 'half' : 'full';
  if (type === 'dessert') return n >= 5 ? 'small' : 'full';
  throw new Error(`unknown course type: ${type}`);
}

export function portionFactor(portion: string): number {
  const f = PORTION_FACTORS[portion];
  if (f === undefined) throw new Error(`unknown portion: ${portion}`);
  return f;
}

function ordered(counts: Record<string, number>): string[] {
  const out: string[] = [];
  for (const t of COURSE_TYPES) {
    const k = Math.max(0, Math.trunc(counts[t] ?? 0));
    for (let i = 0; i < k; i++) out.push(t);
  }
  return out;
}

function baseTypes(n: number): string[] {
  switch (n) {
    case 1:
      return ['main'];
    case 2:
      return ['main', 'dessert'];
    case 3:
      return ['appetizer', 'main', 'dessert'];
    case 4:
      return ['appetizer', 'soup', 'main', 'dessert'];
    case 5:
      return ['amuse', 'appetizer', 'salad', 'main', 'dessert'];
    case 6:
      return ['amuse', 'appetizer', 'soup', 'salad', 'main', 'dessert'];
    case 7:
      return ['amuse', 'appetizer', 'soup', 'salad', 'fish', 'main', 'dessert'];
    case 8:
      return ['amuse', 'appetizer', 'soup', 'salad', 'fish', 'main', 'cheese', 'dessert'];
    case 9:
      return ['amuse', 'appetizer', 'soup', 'salad', 'fish', 'intermezzo', 'main', 'cheese', 'dessert'];
  }
  // Beyond ten courses a tasting menu repeats its small courses before the main:
  // an extra appetizer, then an extra fish, alternating.
  const counts: Record<string, number> = {};
  for (const t of COURSE_TYPES) counts[t] = 1;
  const extra = n - 10;
  for (let i = 0; i < extra; i++) counts[i % 2 === 0 ? 'appetizer' : 'fish'] += 1;
  return ordered(counts);
}

/** The classical service for an n-course menu, 1 ≤ n ≤ MAX_COURSES. */
export function defaultStructure(n: number): Slot[] {
  if (!Number.isInteger(n) || n < 1 || n > MAX_COURSES) {
    throw new RangeError(`course count must be between 1 and ${MAX_COURSES}`);
  }
  return baseTypes(n).map((type) => ({ type, portion: portionFor(type, n) }));
}

/** Per-type counts, every type present (zero when absent), in service order. */
export function countsOf(slots: Slot[]): Record<CourseType, number> {
  const counts = Object.fromEntries(COURSE_TYPES.map((t) => [t, 0])) as Record<CourseType, number>;
  for (const s of slots) if (isCourseType(s.type)) counts[s.type] += 1;
  return counts;
}

/** Rebuild the ordered slot list from per-type counts. Unknown types are ignored and
 *  the total is not forced to `n` — `validate` reports that. Labels key by "type" or
 *  "type#k" (0-based occurrence). */
export function quantify(
  n: number,
  counts: Record<string, number>,
  labels: Record<string, string> = {}
): Slot[] {
  const slots: Slot[] = [];
  for (const t of COURSE_TYPES) {
    const k = Math.max(0, Math.trunc(counts[t] ?? 0));
    for (let i = 0; i < k; i++) {
      const label = labels[`${t}#${i}`] || (k === 1 ? labels[t] : undefined) || undefined;
      const slot: Slot = { type: t, portion: portionFor(t, n) };
      if (label) slot.label = label;
      slots.push(slot);
    }
  }
  return slots;
}

/** Everything wrong with a structure, in document order. Empty means valid. */
export function validate(n: number, slots: Slot[]): Issue[] {
  const issues: Issue[] = [];
  if (n < 1 || n > MAX_COURSES) {
    issues.push({ code: 'count-range', severity: 'error', message: `A menu has between 1 and ${MAX_COURSES} courses.` });
  }
  slots.forEach((s, i) => {
    if (!RANK.has(s.type)) {
      issues.push({ code: 'unknown-type', severity: 'error', message: `Unknown course type: ${s.type}.`, index: i });
    }
  });
  const known = slots.filter((s) => RANK.has(s.type));
  if (slots.length !== n) {
    issues.push({ code: 'count', severity: 'error', message: `${slots.length} courses laid out for a ${n}-course menu.` });
  }
  for (let i = 1; i < known.length; i++) {
    if ((RANK.get(known[i].type) ?? 0) < (RANK.get(known[i - 1].type) ?? 0)) {
      const a = COURSE_LABELS[known[i].type as CourseType];
      const b = COURSE_LABELS[known[i - 1].type as CourseType];
      issues.push({ code: 'order', severity: 'error', message: `${a} cannot follow ${b}.`, index: slots.indexOf(known[i]) });
      break;
    }
  }
  const mains = known.filter((s) => s.type === 'main').length;
  if (mains > 1 && n < 9) {
    issues.push({ code: 'too-many-mains', severity: 'error', message: 'One main course unless the menu runs to nine or more.' });
  }
  if (known.length > 0 && mains === 0) {
    issues.push({ code: 'no-main', severity: 'warning', message: 'No main course.' });
  }
  if (n >= 3 && known.length > 0 && !known.some((s) => s.type === 'dessert')) {
    issues.push({ code: 'no-dessert', severity: 'warning', message: 'No dessert.' });
  }
  return issues;
}
