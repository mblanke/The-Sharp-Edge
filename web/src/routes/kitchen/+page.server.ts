import { fail } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { ApiError, createGear, deleteGear, listGear, updateGear } from '$lib/api';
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
export const load: PageServerLoad = async ({ fetch }) => ({ gear: await listGear(fetch) });

export const actions: Actions = {
  add: async ({ fetch, request }) => {
    const data = await request.formData();
    const name = String(data.get('name') ?? '').trim();
    const kind = String(data.get('kind') ?? 'tool');
    if (!name) return fail(400, { message: 'A name, please' });
    if (!(EQUIPMENT_KINDS as readonly string[]).includes(kind)) {
      return fail(400, { message: `Unknown kind ${kind}` });
    }
    return guarded(() =>
      createGear(fetch, { kind, name, gf_dedicated: data.get('gf_dedicated') === 'on' }).then(() => ({
        ok: true
      }))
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
  }
};
