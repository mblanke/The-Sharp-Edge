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
  const [recipe, versions, sessions, annotations, english] = await Promise.all([
    getRecipe(fetch, params.slug),
    getVersions(fetch, params.slug),
    getCookSessions(fetch, params.slug, 1).catch(() => []),
    fetch(`${API_URL}/api/v1/recipes/${encodeURIComponent(params.slug)}/annotations`)
      .then((r) => (r.ok ? r.json() : { annotated: false, annotations: [] }))
      .catch(() => ({ annotated: false, annotations: [] })),
    fetch(`${API_URL}/api/v1/recipes/${encodeURIComponent(params.slug)}/translations/en`)
      .then((r) => (r.ok ? r.json() : { available: false }))
      .catch(() => ({ available: false }))
  ]);
  // Shared gear, for the household's celiac members. The server has computed this on
  // request for weeks and nothing ever requested it, so a cutting board shared with
  // bread never reached the one person it matters to (CLAUDE.md §1).
  //
  // Three states, not two. No celiac at the table: nothing to say. A celiac, and the
  // check ran: the list, possibly empty. A celiac, and the check *failed*: that has to
  // be said, because rendering nothing would look exactly like "nothing shared".
  const diners = await listDiners(fetch).catch(() => null);
  // Every celiac on the list, guest or household. This filtered on `household`, so
  // a celiac guest typed into /table was the one person the check was for and the
  // one person it silently skipped — the server names the colander for any diner it
  // is asked about, and nothing else consumes that answer (CLAUDE.md §1).
  const celiac = (diners ?? [])
    .filter((d) => d.constraints.includes('celiac'))
    .map((d) => d.id);
  let sharedGear: SharedGear[] | null = [];
  if (diners === null) {
    sharedGear = null;
  } else if (celiac.length) {
    sharedGear = await checkEquipment(fetch, params.slug, celiac)
      .then((c) => c.cross_contamination)
      .catch(() => null);
  }

  // Everyone who lives here; guests are added for a meal, not assumed at every recipe.
  // A reference card is not a meal, and nobody with a constraint means no verdict:
  // a green "ok" that meant "nobody asked" would be a lie.
  const household = (diners ?? []).filter((d) => d.household && d.constraints.length).map((d) => d.id);
  const [verdict, ceiling] = await Promise.all([
    household.length && recipe.category !== 'Reference'
      ? getVerdict(fetch, params.slug, household).catch(() => null)
      : null,
    getCeiling(fetch, params.slug).catch(() => null)
  ]);

  return {
    recipe,
    verdict,
    ceiling,
    celiacAtTable: celiac.length > 0,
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
