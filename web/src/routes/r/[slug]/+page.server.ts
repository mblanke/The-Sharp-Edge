import { env } from '$env/dynamic/private';
import { fail } from '@sveltejs/kit';
import {
  addRecipeToShopping,
  ApiError,
  checkEquipment,
  getCeiling,
  getCookSessions,
  getVerdict,
  getRecipe,
  getVersions,
  listDiners,
  type SharedGear
} from '$lib/api';
import type { Actions, PageServerLoad } from './$types';

const API_URL = env.API_URL ?? 'http://localhost:8000';

export interface Translation {
  lang: string;
  title: string;
  meta: string | null;
  ingredients: { amount: number; unit: string; name: string; section?: string | null }[];
  steps: { text: string; timer_seconds: number | null }[];
  notes: string[];
}

export interface Annotation {
  step_index: number;
  phrase: string;
  title: string | null;
  source_path: string | null;
  heading: string | null;
  page: number | null;
  snippet: string | null;
}

export const load: PageServerLoad = async ({ fetch, params }) => {
  // One batch for everything that does not depend on another answer: this is the QR
  // landing, and every serial round trip here is felt at the counter.
  const [recipe, versions, sessions, annotations, english, diners, ceiling] = await Promise.all([
    getRecipe(fetch, params.slug),
    getVersions(fetch, params.slug),
    getCookSessions(fetch, params.slug, 1).catch(() => []),
    fetch(`${API_URL}/api/v1/recipes/${encodeURIComponent(params.slug)}/annotations`)
      .then((r) => (r.ok ? r.json() : { annotated: false, annotations: [] }))
      .catch(() => ({ annotated: false, annotations: [] })),
    fetch(`${API_URL}/api/v1/recipes/${encodeURIComponent(params.slug)}/translations/en`)
      .then((r) => (r.ok ? r.json() : { available: false }))
      .catch(() => ({ available: false })),
    listDiners(fetch).catch(() => null),
    getCeiling(fetch, params.slug).catch(() => null)
  ]);
  // Shared gear and the verdict, for everyone on the list. Three states, not two:
  // nobody with a constraint (nothing to say), the check ran (possibly empty), and the
  // check *failed* (null) — rendering nothing then would read as "all clear" (CLAUDE.md §1).
  // Every diner, guest or household: a celiac guest typed into /table is the one
  // person the check is for, and filtering on `household` once skipped exactly them.
  const celiac = (diners ?? []).filter((d) => d.constraints.includes('celiac')).map((d) => d.id);
  const constrained = (diners ?? []).filter((d) => d.constraints.length).map((d) => d.id);
  const [sharedGear, verdict] = await Promise.all([
    diners === null
      ? null
      : celiac.length
        ? checkEquipment(fetch, params.slug, celiac).then((c) => c.cross_contamination).catch(() => null)
        : ([] as SharedGear[]),
    // A reference card is not a meal; no constraint means no verdict, never a green "ok".
    recipe.category === 'Reference' || (diners !== null && !constrained.length)
      ? undefined
      : diners === null
        ? null
        : getVerdict(fetch, params.slug, constrained).catch(() => null)
  ]);

  return {
    recipe,
    verdict,
    ceiling,
    celiacAtTable: celiac.length > 0,
    // The union of everyone's constraints, so a swap never offers what one of them avoids.
    // null when the table could not be read: the page then offers no swaps at all.
    tableConstraints: diners === null ? null : [...new Set(diners.flatMap((d) => d.constraints))],
    sharedGear,
    // API order is oldest-first (the iOS contract); the switcher shows newest first
    versions: [...versions].sort((a, b) => b.version - a.version),
    lastCooked: sessions[0] ?? null,
    annotated: Boolean(annotations.annotated),
    annotations: (annotations.annotations ?? []) as Annotation[],
    english: english.available ? (english as Translation) : null
  };
};

export const actions: Actions = {
  // Reading aid, not an edit: the stored recipe keeps the cook's own language.
  // The API caches per version, so this is slow once and instant afterwards.
  translate: async ({ fetch, params }) => {
    const res = await fetch(
      `${API_URL}/api/v1/recipes/${encodeURIComponent(params.slug)}/translations/en`,
      { method: 'POST', headers: { authorization: `Bearer ${env.API_TOKEN ?? ''}` } }
    );
    if (!res.ok) return fail(res.status >= 500 ? 502 : res.status,
                             { message: 'Could not translate this recipe' });
    return { translated: true };
  },

  // A write, so the bearer token stays server-side — the same rule the editor follows.
  addToList: async ({ fetch, params, request }) => {
    const data = await request.formData();
    const target = Number(data.get('target')) || null;
    try {
      await addRecipeToShopping(fetch, params.slug, target);
    } catch (e) {
      if (e instanceof ApiError) return fail(e.status >= 500 ? 502 : e.status, { message: e.message });
      return fail(502, { message: 'Could not reach the server' });
    }
    return { added: true };
  },

  illuminate: async ({ fetch, params }) => {
    const res = await fetch(
      `${API_URL}/api/v1/recipes/${encodeURIComponent(params.slug)}/annotate`,
      { method: 'POST', headers: { authorization: `Bearer ${env.API_TOKEN ?? ''}` } }
    );
    if (!res.ok) return fail(res.status >= 500 ? 502 : res.status, { message: 'annotation failed' });
    return { ok: true };
  }
};
