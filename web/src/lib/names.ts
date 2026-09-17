/** The shopping list's merge key, ported from `api/app/services/shopping.py`
 *  (`normalise_name`) and pinned by `shared/fixtures/shopping.normalise_name.json`.
 *  "Beef chuck, cut into 1-inch cubes" → "beef chuck". The density and pantry tables
 *  key on it too, so one port serves all three. */

// Food words that end in 's' but are already singular. A suffix rule cannot tell
// "molasses" from "limes", so the exceptions are listed rather than guessed at.
const NOT_PLURAL = new Set([
  'asparagus', 'molasses', 'couscous', 'hummus', 'watercress', 'cress', 'bass',
  'chard', 'swiss chard', 'brussels', 'greens', 'grits', 'oats', 'capers'
]);

export function normaliseName(name: string): string {
  let head = name.split(',')[0];
  head = head.normalize('NFKD').replace(/[̀-ͯ]/g, '');
  head = head.replace(/\([^)]*\)/g, ' ');
  head = head.replace(/[^a-zA-Z0-9 ]+/g, ' ');
  head = head.replace(/\s+/g, ' ').trim().toLowerCase();
  if (
    head.length > 3 &&
    head.endsWith('s') &&
    !NOT_PLURAL.has(head) &&
    !/(ss|us|is)$/.test(head)
  ) {
    head = head.slice(0, -1);
  }
  return head;
}
