/** The sharp edge itself: when a knife is due for the stones.
 *
 *  A literal port of `api/app/services/knives.py`, pinned case-for-case by
 *  `shared/fixtures/knives.*.json` (CLAUDE.md §14). A sharpening interval by steel
 *  family, a fortnightly hone, and a cook count that brings the stones forward.
 *  Dates are ISO calendar days. */

export const SHARPEN_INTERVAL_DAYS: Record<string, number> = { carbon: 90, stainless: 120, powder: 180, ceramic: 365 };
export const DEFAULT_SHARPEN_INTERVAL_DAYS = 120;
export const HONE_INTERVAL_DAYS = 14;
export const COOKS_BETWEEN_SHARPENINGS = 40;

export const STEEL_FAMILIES: [string, string[]][] = [
  ['powder', ['sg2', 'r2', 'zdp', 'hap40', 'srs', 'powder', 'magnacut', 's35vn', 's30v', 'cpm']],
  ['carbon', ['carbon', 'white', 'blue', 'aogami', 'shirogami', '1095', '52100', '52100']],
  ['ceramic', ['ceramic', 'zirconia']],
  ['stainless', ['stainless', 'vg10', 'vg-10', 'aus', 'x50', 'molybdenum', 'inox', 'ginsan', 'g3', 'aeb', '14c28n', '440']]
];

export interface KnifeSession {
  at: string;
  kind: string;
}

export interface KnifeStatus {
  family: string;
  interval_days: number;
  sharpen_due: boolean;
  hone_due: boolean;
  days_since_sharpen: number | null;
  days_since_hone: number | null;
  next_sharpen_in_days: number | null;
  reason: string;
}

export function steelFamily(steel: string | null | undefined): string {
  const s = (steel ?? '').trim().toLowerCase();
  if (!s) return 'unknown';
  for (const [family, terms] of STEEL_FAMILIES) if (terms.some((t) => s.includes(t))) return family;
  return 'unknown';
}

/** Days since the Unix epoch for an ISO calendar day, or null. */
function dayNumber(day: string | null | undefined): number | null {
  if (!day) return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(day));
  if (!m) return null;
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  if (mo < 1 || mo > 12 || d < 1 || d > 31) return null;
  const ms = Date.UTC(y, mo - 1, d);
  const back = new Date(ms);
  if (back.getUTCFullYear() !== y || back.getUTCMonth() !== mo - 1 || back.getUTCDate() !== d) return null;
  return Math.floor(ms / 86_400_000);
}

function last(sessions: KnifeSession[], kinds: string[]): number | null {
  let best: number | null = null;
  for (const s of sessions) {
    if (!kinds.includes(String(s.kind ?? ''))) continue;
    const d = dayNumber(s.at);
    if (d !== null && (best === null || d > best)) best = d;
  }
  return best;
}

export function knifeStatus(
  knife: { steel?: string | null },
  sessions: KnifeSession[],
  today: string,
  cooksSinceSharpen = 0
): KnifeStatus {
  const now = dayNumber(today);
  if (now === null) throw new Error('today must be an ISO date');
  const family = steelFamily(knife.steel);
  const interval = SHARPEN_INTERVAL_DAYS[family] ?? DEFAULT_SHARPEN_INTERVAL_DAYS;
  const lastSharpen = last(sessions, ['sharpen']);
  const lastHone = last(sessions, ['hone', 'strop', 'sharpen']);
  const daysSharpen = lastSharpen === null ? null : now - lastSharpen;
  const daysHone = lastHone === null ? null : now - lastHone;
  const cooks = Math.max(0, Math.trunc(cooksSinceSharpen || 0));

  let sharpenDue: boolean;
  let reason: string;
  if (lastSharpen === null) {
    sharpenDue = true; reason = 'never sharpened';
  } else if (daysSharpen !== null && daysSharpen >= interval) {
    sharpenDue = true; reason = `${daysSharpen} days since the stones`;
  } else if (cooks >= COOKS_BETWEEN_SHARPENINGS) {
    sharpenDue = true; reason = `${cooks} cooks since the stones`;
  } else {
    sharpenDue = false; reason = '';
  }
  const honeDue = !sharpenDue && (daysHone === null || daysHone >= HONE_INTERVAL_DAYS);
  if (honeDue && !reason) reason = daysHone !== null ? 'due for a hone' : 'never honed';
  const byDate = daysSharpen === null ? null : interval - daysSharpen;
  const byCooks = lastSharpen !== null && cooks ? COOKS_BETWEEN_SHARPENINGS - cooks : null;
  const candidates = [byDate, byCooks].filter((x): x is number => x !== null);
  const nextIn = candidates.length ? Math.max(0, Math.min(...candidates)) : null;
  return {
    family,
    interval_days: interval,
    sharpen_due: sharpenDue,
    hone_due: honeDue,
    days_since_sharpen: daysSharpen,
    days_since_hone: daysHone,
    next_sharpen_in_days: nextIn,
    reason
  };
}
