import { env } from '$env/dynamic/private';
import { error } from '@sveltejs/kit';
import { problemDetail } from './problem';
import type {
  Ingredient,
  RecipeCard,
  RecipeCreate,
  RecipeFull,
  RecipeUpdate,
  RecipeVersion,
  ShoppingItem
} from './types';

/** Server-side API client — load functions run in the web container and
 *  reach the api container over the compose network (API_URL). */
const API_URL = env.API_URL ?? 'http://localhost:8000';

async function get<T>(fetchFn: typeof fetch, path: string): Promise<T> {
  const res = await fetchFn(`${API_URL}/api/v1${path}`);
  if (!res.ok) {
    throw error(res.status === 404 ? 404 : 502, res.status === 404 ? 'Not found' : 'API unavailable');
  }
  return res.json() as Promise<T>;
}

export const listRecipes = (fetchFn: typeof fetch, status: 'active' | 'draft' | 'all' = 'active') =>
  get<RecipeCard[]>(fetchFn, status === 'active' ? '/recipes' : `/recipes?status=${status}`);

/** Drafts awaiting review — never thrown on failure; a queue that cannot load is empty. */
export const listDrafts = (fetchFn: typeof fetch) =>
  listRecipes(fetchFn, 'draft').catch(() => [] as RecipeCard[]);

export interface BatchResult {
  created: {
    slug: string;
    title: string;
    source?: string | null;
    gf_risks: { ingredient: string; term: string; why: string }[];
  }[];
  failed: { item: string; error: string }[];
}

/** Many links → drafts; each failure is reported, the rest carry on. */
export async function batchImportUrls(fetchFn: typeof fetch, urls: string[]): Promise<BatchResult> {
  const res = await fetchFn(`${API_URL}/api/v1/import/batch`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', authorization: `Bearer ${env.API_TOKEN ?? ''}` },
    body: JSON.stringify({ urls })
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
  return res.json();
}

/** Many photographed pages → drafts, read by the local vision model. */
export async function batchImportPhotos(fetchFn: typeof fetch, photos: File[]): Promise<BatchResult> {
  const body = new FormData();
  for (const p of photos) body.append('photos', p, p.name);
  const res = await fetchFn(`${API_URL}/api/v1/import/batch/photos`, {
    method: 'POST',
    headers: { authorization: `Bearer ${env.API_TOKEN ?? ''}` },
    body
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
  return res.json();
}

export const getRecipe = (fetchFn: typeof fetch, slug: string) =>
  get<RecipeFull>(fetchFn, `/recipes/${encodeURIComponent(slug)}`);

/** Full version history, newest first. */
export const getVersions = (fetchFn: typeof fetch, slug: string) =>
  get<RecipeVersion[]>(fetchFn, `/recipes/${encodeURIComponent(slug)}/versions`);

export interface ScaledIngredient extends Ingredient {
  scaled_amount: number;
  display: string;
}

/** Server-canonical scaling (§8) — used by cook mode and the shopping list. */
export async function scaleRecipe(
  fetchFn: typeof fetch,
  slug: string,
  targetYield: number
): Promise<ScaledIngredient[]> {
  const res = await fetchFn(`${API_URL}/api/v1/recipes/${encodeURIComponent(slug)}/scale`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ target_yield: targetYield })
  });
  if (!res.ok) throw error(502, 'scaling failed');
  const body = (await res.json()) as { ingredients: ScaledIngredient[] };
  return body.ingredients;
}

/** Raised when the API rejects a write; `.detail` carries the problem+json message. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message);
  }
}

// ---------------------------------------------------------------- cook sessions

export interface CookSession {
  id: string;
  started_at: string;
  finished_at: string;
  scaled_yield: number;
  notes: string | null;
}

export const getCookSessions = (fetchFn: typeof fetch, slug: string, limit = 1) =>
  get<CookSession[]>(fetchFn, `/recipes/${encodeURIComponent(slug)}/sessions?limit=${limit}`);

/** Server-side only (token from env). */
export async function logCookSession(
  fetchFn: typeof fetch,
  slug: string,
  payload: { started_at?: string; scaled_yield: number; notes?: string }
): Promise<CookSession> {
  const res = await fetchFn(`${API_URL}/api/v1/recipes/${encodeURIComponent(slug)}/sessions`, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      authorization: `Bearer ${env.API_TOKEN ?? ''}`
    },
    body: JSON.stringify(payload)
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
  return res.json() as Promise<CookSession>;
}

// ---------------------------------------------------------------- meal plan

export interface PlanEntry {
  id: string;
  date: string;
  meal: 'breakfast' | 'lunch' | 'dinner';
  scaled_yield: number;
  recipe_slug: string;
  recipe_title: string;
  gf: boolean;
}

export interface WeekPlan {
  week: string; // Monday
  entries: PlanEntry[];
}

export const getWeekPlan = (fetchFn: typeof fetch, week?: string) =>
  get<WeekPlan>(fetchFn, `/plan${week ? `?week=${week}` : ''}`);

/** Authorized plan mutations — server-side only (token from env, like updateRecipe). */
async function planWrite<T>(
  fetchFn: typeof fetch,
  method: string,
  path: string,
  body?: unknown
): Promise<T> {
  const res = await fetchFn(`${API_URL}/api/v1${path}`, {
    method,
    headers: {
      'content-type': 'application/json',
      authorization: `Bearer ${env.API_TOKEN ?? ''}`
    },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
  return res.json() as Promise<T>;
}

export const planUpsert = (
  fetchFn: typeof fetch,
  entry: { date: string; meal: string; recipe_slug: string; scaled_yield?: number }
) => planWrite<WeekPlan>(fetchFn, 'POST', '/plan', entry);

export const planRemove = (fetchFn: typeof fetch, entryId: string) =>
  planWrite<WeekPlan>(fetchFn, 'DELETE', `/plan/${entryId}`);

/** Push the week's planned recipes into the running shopping list (shared with iOS). */
export const planPushToShopping = (fetchFn: typeof fetch, week: string) =>
  planWrite<{ items: ShoppingItem[] }>(fetchFn, 'POST', `/plan/shopping-list?week=${week}`);

// ---------------------------------------------------------------- shopping list

export const getShopping = async (fetchFn: typeof fetch) =>
  (await get<{ items: ShoppingItem[] }>(fetchFn, '/shopping')).items;

/** Plain text for pasting into Notes or AnyList — one item per line, aisle headings. */
export async function getShoppingText(fetchFn: typeof fetch): Promise<string> {
  const res = await fetchFn(`${API_URL}/api/v1/shopping/text`);
  return res.ok ? res.text() : '';
}

export async function setChecked(fetchFn: typeof fetch, id: string, checked: boolean) {
  const res = await fetchFn(`${API_URL}/api/v1/shopping/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    headers: { 'content-type': 'application/json', authorization: `Bearer ${env.API_TOKEN ?? ''}` },
    body: JSON.stringify({ checked })
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
}

export async function clearShopping(fetchFn: typeof fetch, checkedOnly: boolean) {
  const res = await fetchFn(`${API_URL}/api/v1/shopping?checked_only=${checkedOnly}`, {
    method: 'DELETE',
    headers: { authorization: `Bearer ${env.API_TOKEN ?? ''}` }
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
}

export async function addRecipeToShopping(
  fetchFn: typeof fetch,
  slug: string,
  targetYield: number | null
) {
  const res = await fetchFn(`${API_URL}/api/v1/shopping/add`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', authorization: `Bearer ${env.API_TOKEN ?? ''}` },
    body: JSON.stringify({ slug, target_yield: targetYield })
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
}

/** Translate a draft's words into another language; amounts never change. */
export async function translateRecipe(
  fetchFn: typeof fetch,
  payload: Record<string, unknown>,
  target = 'en'
): Promise<Record<string, unknown>> {
  const res = await fetchFn(`${API_URL}/api/v1/recipes/translate`, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      authorization: `Bearer ${env.API_TOKEN ?? ''}`
    },
    body: JSON.stringify({ ...payload, target })
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
  return res.json() as Promise<Record<string, unknown>>;
}

export async function createRecipe(
  fetchFn: typeof fetch,
  payload: RecipeCreate
): Promise<RecipeFull> {
  const res = await fetchFn(`${API_URL}/api/v1/recipes`, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      authorization: `Bearer ${env.API_TOKEN ?? ''}`
    },
    body: JSON.stringify(payload)
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
  return res.json() as Promise<RecipeFull>;
}

/** PUT a new version (append-only, CLAUDE.md §6). Bearer token stays server-side;
 *  the browser never sees it — only call this from load/actions, never the client. */
export async function updateRecipe(
  fetchFn: typeof fetch,
  slug: string,
  payload: RecipeUpdate
): Promise<RecipeFull> {
  const res = await fetchFn(`${API_URL}/api/v1/recipes/${encodeURIComponent(slug)}`, {
    method: 'PUT',
    headers: {
      'content-type': 'application/json',
      authorization: `Bearer ${env.API_TOKEN ?? ''}`
    },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    const detail = await problemDetail(res);
    throw new ApiError(detail, res.status);
  }
  return res.json() as Promise<RecipeFull>;
}

// ---------------------------------------------------------------- conversations (writes)

async function authed(fetchFn: typeof fetch, method: string, path: string, body?: unknown) {
  const res = await fetchFn(`${API_URL}/api/v1${path}`, {
    method,
    headers: {
      ...(body !== undefined ? { 'content-type': 'application/json' } : {}),
      authorization: `Bearer ${env.API_TOKEN ?? ''}`
    },
    body: body !== undefined ? JSON.stringify(body) : undefined
  });
  if (!res.ok) throw new ApiError(await problemDetail(res), res.status);
  return res;
}

/** Thumbs up/down on an answer; null clears it. Feeds the retrieval golden set. */
export const setMessageFeedback = (
  fetchFn: typeof fetch,
  conversationId: string,
  messageId: string,
  feedback: 'up' | 'down' | null
) =>
  authed(fetchFn, 'POST', `/conversations/${encodeURIComponent(conversationId)}/messages/${encodeURIComponent(messageId)}/feedback`, {
    feedback
  });

export const renameConversation = (fetchFn: typeof fetch, id: string, title: string) =>
  authed(fetchFn, 'PATCH', `/conversations/${encodeURIComponent(id)}`, { title });

export const deleteConversation = (fetchFn: typeof fetch, id: string) =>
  authed(fetchFn, 'DELETE', `/conversations/${encodeURIComponent(id)}`);

// ---------------------------------------------------------------- who is eating, and the kit

/** Someone the kitchen cooks for. `constraints` are `lib/constraints` names. */
export interface Diner {
  id: string;
  name: string;
  constraints: string[];
  household: boolean;
}

/** One piece of the batterie. `gf_dedicated` means it never touches gluten. */
export interface Gear {
  id: string;
  kind: string;
  name: string;
  capacity_ml?: number | null;
  width_mm?: number | null;
  depth_mm?: number | null;
  count: number;
  gf_dedicated: boolean;
  notes?: string | null;
}

/** A step that reaches for shared gear that keeps gluten around. */
export interface SharedGear {
  step_index: number | null;
  kind: string;
  name: string;
}

export interface EquipmentCheck {
  missing: { kind: string; name?: string | null; step_index?: number | null }[];
  cross_contamination: SharedGear[];
}

// These read with the token even where the server does not yet demand one: a diner's
// constraints are health information about a named person, and the reads should not
// depend on that route staying open.
export const listDiners = async (fetchFn: typeof fetch) =>
  (await authed(fetchFn, 'GET', '/diners')).json() as Promise<Diner[]>;

export const createDiner = (
  fetchFn: typeof fetch,
  body: { name: string; constraints: string[]; household: boolean }
) => authed(fetchFn, 'POST', '/diners', body);

export const deleteDiner = (fetchFn: typeof fetch, id: string) =>
  authed(fetchFn, 'DELETE', `/diners/${encodeURIComponent(id)}`);

export const listGear = async (fetchFn: typeof fetch) =>
  (await authed(fetchFn, 'GET', '/equipment')).json() as Promise<Gear[]>;

export const createGear = (
  fetchFn: typeof fetch,
  body: { kind: string; name: string; gf_dedicated: boolean; capacity_ml?: number | null }
) => authed(fetchFn, 'POST', '/equipment', body);

/** What is in the house, one item per merge key (`/pantry`). */
export interface PantryItem {
  key: string;
  name: string;
  added_at: string;
}

export const listPantry = async (fetchFn: typeof fetch) =>
  (await authed(fetchFn, 'GET', '/pantry')).json() as Promise<PantryItem[]>;

export const addPantry = (fetchFn: typeof fetch, names: string[]) =>
  authed(fetchFn, 'POST', '/pantry', { names });

export const removePantry = (fetchFn: typeof fetch, key: string) =>
  authed(fetchFn, 'DELETE', `/pantry/${encodeURIComponent(key)}`);

// A PUT replaces the record, so every field goes back — leaving out capacity and size
// would wipe them on a toggle, the same shape as the equipment-needs wipe fixed earlier.
export const updateGear = (fetchFn: typeof fetch, gear: Gear) =>
  authed(fetchFn, 'PUT', `/equipment/${encodeURIComponent(gear.id)}`, {
    kind: gear.kind,
    name: gear.name,
    capacity_ml: gear.capacity_ml ?? null,
    width_mm: gear.width_mm ?? null,
    depth_mm: gear.depth_mm ?? null,
    count: gear.count,
    gf_dedicated: gear.gf_dedicated,
    notes: gear.notes ?? null
  });

export const deleteGear = (fetchFn: typeof fetch, id: string) =>
  authed(fetchFn, 'DELETE', `/equipment/${encodeURIComponent(id)}`);

/** Can these diners eat it (services/constraints.py), and why not. */
export interface Verdict {
  verdict: 'ok' | 'warn' | 'swap' | 'fail';
  issues: { constraint: string; ingredient?: string | null; reason: string; severity: string; diners: string[] }[];
}

export const getVerdict = async (fetchFn: typeof fetch, slug: string, dinerIds: string[]) =>
  (await authed(
    fetchFn,
    'GET',
    `/recipes/${encodeURIComponent(slug)}/constraints?diners=${dinerIds.map(encodeURIComponent).join(',')}`
  )).json() as Promise<Verdict>;

/** How far a recipe scales before it outgrows the largest vessel owned. */
export interface Ceiling {
  max_factor: number | null;
  limiting: string | null;
}

export const getCeiling = (fetchFn: typeof fetch, slug: string) =>
  get<Ceiling>(fetchFn, `/recipes/${encodeURIComponent(slug)}/ceiling`);

/** Recipes in "what can I make" order, each naming what the pantry lacks. */
export const rankByPantry = (fetchFn: typeof fetch) =>
  get<(RecipeCard & { missing: number; missing_names: string[] })[]>(fetchFn, '/recipes?rank=pantry');

/** What the kitchen lacks for a recipe, and — when a diner is celiac — the shared gear. */
export const checkEquipment = async (fetchFn: typeof fetch, slug: string, dinerIds: string[]) =>
  (await authed(
    fetchFn,
    'GET',
    `/recipes/${encodeURIComponent(slug)}/equipment-check?diners=${dinerIds.map(encodeURIComponent).join(',')}`
  )).json() as Promise<EquipmentCheck>;
