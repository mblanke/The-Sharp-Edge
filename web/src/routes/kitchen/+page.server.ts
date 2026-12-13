import { fail } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import {
  addPantry,
  ApiError,
  createGear,
  deleteGear,
  listGear,
  listPantry,
  rankByPantry,
  removePantry,
  updateGear
} from '$lib/api';
import { EQUIPMENT_KINDS } from '$lib/equipment';

async function guarded<T>(op: () => Promise<T>) {
  try {
    return await op();
  } catch (e) {
    if (e instanceof ApiError) return fail(e.status >= 500 ? 502 : e.status, { message: e.message });
    return fail(502, { message: 'Could not reach the server' });
  }
}

// The batterie. `cross_contamination` needs to know what the kitchen owns and which of
// it is kept gluten-free, and no screen could record either — so the check that warns
// a celiac about a shared colander had never once had a colander to warn about.
export const load: PageServerLoad = async ({ fetch }) => {
  // The pantry is a convenience; the gear list is where GF-only is recorded, so it loads alone if need be.
  const [gear, pantry] = await Promise.all([listGear(fetch), listPantry(fetch).catch(() => [])]);
  const canMake = pantry.length ? await rankByPantry(fetch).catch(() => []) : [];
  return { gear, pantry, canMake: canMake.slice(0, 12) };
};

export const actions: Actions = {
  add: async ({ fetch, request }) => {
    const data = await request.formData();
    const name = String(data.get('name') ?? '').trim();
    const kind = String(data.get('kind') ?? 'tool');
    if (!name) return fail(400, { message: 'A name, please' });
    if (!(EQUIPMENT_KINDS as readonly string[]).includes(kind)) {
      return fail(400, { message: `Unknown kind ${kind}` });
    }
    // Entered in litres: nobody knows their stockpot in millilitres. The scale stepper
    // stops at the largest vessel, so a pot with no volume never limits anything.
    const litres = Number(String(data.get('litres') ?? '').replace(',', '.'));
    const capacity_ml = litres > 0 ? Math.round(litres * 1000) : null;
    return guarded(() =>
      createGear(fetch, { kind, name, capacity_ml, gf_dedicated: data.get('gf_dedicated') === 'on' }).then(
        () => ({ ok: true })
      )
    );
  },
  dedicate: async ({ fetch, request }) => {
    const data = await request.formData();
    const id = String(data.get('id'));
    return guarded(async () => {
      const current = (await listGear(fetch)).find((g) => g.id === id);
      if (!current) return fail(404, { message: 'That piece is gone' });
      await updateGear(fetch, { ...current, gf_dedicated: data.get('gf_dedicated') === 'true' });
      return { ok: true };
    });
  },
  remove: async ({ fetch, request }) => {
    const data = await request.formData();
    return guarded(() => deleteGear(fetch, String(data.get('id'))).then(() => ({ ok: true })));
  },
  // "eggs, butter" or one per line: each becomes an item under its merge key.
  stock: async ({ fetch, request }) => {
    const data = await request.formData();
    const names = String(data.get('names') ?? '')
      .split(/[,\n]/)
      .map((n) => n.trim())
      .filter(Boolean);
    if (!names.length) return fail(400, { message: 'Name something to add' });
    return guarded(() => addPantry(fetch, names).then(() => ({ ok: true })));
  },
  unstock: async ({ fetch, request }) => {
    const data = await request.formData();
    return guarded(() => removePantry(fetch, String(data.get('key'))).then(() => ({ ok: true })));
  }
};
