import { fail } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { ApiError, createDiner, deleteDiner, listDiners } from '$lib/api';
import { CONSTRAINTS } from '$lib/constraints';

async function guarded<T>(op: () => Promise<T>) {
  try {
    return await op();
  } catch (e) {
    if (e instanceof ApiError) return fail(e.status >= 500 ? 502 : e.status, { message: e.message });
    return fail(502, { message: 'Could not reach the server' });
  }
}

// Who the kitchen cooks for. The server has had diners, constraints and a celiac
// shared-gear check for weeks, and no screen could name a single person — so every
// check that depends on who is at the table answered for an empty table.
export const load: PageServerLoad = async ({ fetch }) => ({ diners: await listDiners(fetch) });

export const actions: Actions = {
  add: async ({ fetch, request }) => {
    const data = await request.formData();
    const name = String(data.get('name') ?? '').trim();
    if (!name) return fail(400, { message: 'A name, please' });
    const constraints = data
      .getAll('constraints')
      .map(String)
      .filter((c) => (CONSTRAINTS as readonly string[]).includes(c));
    return guarded(() =>
      createDiner(fetch, { name, constraints, household: data.get('guest') !== 'on' }).then(() => ({
        ok: true
      }))
    );
  },
  remove: async ({ fetch, request }) => {
    const data = await request.formData();
    return guarded(() => deleteDiner(fetch, String(data.get('id'))).then(() => ({ ok: true })));
  }
};
