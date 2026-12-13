import { fail } from "@sveltejs/kit";
import {
  ApiError,
  batchImportPhotos,
  batchImportUrls,
  listDrafts,
} from "$lib/api";
import type { Actions, PageServerLoad } from "./$types";

export const load: PageServerLoad = async ({ fetch }) => ({
  drafts: await listDrafts(fetch),
});

export const actions: Actions = {
  // A list of links → drafts. The token stays server-side, like every write.
  import: async ({ request, fetch }) => {
    const form = await request.formData();
    const urls = String(form.get("urls") ?? "")
      .split(/\s+/)
      .map((u) => u.trim())
      .filter((u) => /^https?:\/\//i.test(u));
    if (!urls.length)
      return fail(422, {
        message: "Paste one or more http(s) links, one per line.",
      });
    return run(() => batchImportUrls(fetch, urls.slice(0, 50)));
  },
  // A folder of photographed pages → drafts.
  photos: async ({ request, fetch }) => {
    const form = await request.formData();
    const photos = form
      .getAll("photos")
      .filter((p): p is File => p instanceof File && p.size > 0);
    if (!photos.length)
      return fail(422, { message: "Choose one or more photos." });
    return run(() => batchImportPhotos(fetch, photos.slice(0, 50)));
  },
};

async function run(call: () => ReturnType<typeof batchImportUrls>) {
  try {
    return { result: await call() };
  } catch (e) {
    if (e instanceof ApiError)
      return fail(e.status >= 500 ? 502 : e.status, { message: e.message });
    return fail(502, { message: "Could not reach the server" });
  }
}
